"""Das Fenster der Bucket list: links die Ziele, rechts die Notiz zum
gewählten (§4.105)."""

from __future__ import annotations

import json
from collections.abc import Callable
from functools import partial

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QHBoxLayout, QLabel, QMenu, QPlainTextEdit,
                               QPushButton, QSplitter, QVBoxLayout, QWidget)

from poe_view.extras import api
from pvx_bucket_list import goals as g
from pvx_bucket_list import store
from pvx_bucket_list.shared.league_choice import LeagueChoice
from pvx_bucket_list.tree import GoalTree

_HIDE_KEY = "extras/bucket_list/hide_done"
FOLLOW_MS = 2000            # so oft wird nachgesehen, ob in einer anderen Liga gespielt wird
SAVE_MS = 600               # so lange nach dem letzten Buchstaben einer Notiz
MAX_UNDO = 100
MAX_REMOVED = 15            # so viele bietet das Menü an, in der Datei bleiben alle
EMPTY = ("Nothing planned yet.\n\nPress “+ Goal”, or copy a list from anywhere and press Ctrl+V here:\n"
         "o Open goal\nx Finished goal\n   o Indented lines become sub-goals")


class BucketWindow(QDialog):
    def __init__(self, account: Callable[[], str], league: Callable[[], str],
                 leagues: Callable[[], list[str]] = lambda: [], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._account, self._league, self._leagues = account, league, leagues
        self._ort: tuple[str, str] | None = None        # Konto und Liga der gezeigten Liste
        self.board = store.Board([], [])
        self._lesbar, self._gespeichert = True, ""
        self._zurueck: list[str] = []
        self._notiz_gemerkt = False     # die laufende Änderung der Notiz ist schon rücknehmbar
        self._fuellt = False
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips)     # PoE-VIEW2 FALLSTRICKE #117
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint
                            | Qt.WindowType.WindowMinimizeButtonHint)
        api.show_in_taskbar(self)

        self.league_label = QLabel("League:")
        self.league_combo = LeagueChoice(league, self.league_label)
        self.league_combo.setToolTip("Every league has its own list. The first entry is the league you are "
                                     "playing in.")
        self.league_combo.currentIndexChanged.connect(lambda _i: self.refresh())
        self.progress = QLabel()
        self.hide_box = QCheckBox("Hide done")
        self.hide_box.setChecked(api.settings().value(_HIDE_KEY, "false") in (True, "true"))
        self.hide_box.toggled.connect(self._ausblenden)
        kopf = QHBoxLayout()
        for teil in (self.league_label, self.league_combo, self.progress):
            kopf.addWidget(teil)
        kopf.addStretch(1)
        self.expand_button, self.collapse_button = QPushButton("Expand all"), QPushButton("Collapse all")
        for knopf, offen in ((self.expand_button, True), (self.collapse_button, False)):
            knopf.setAutoDefault(False)
            knopf.clicked.connect(partial(self.fold_all, offen))
            kopf.addWidget(knopf)
        kopf.addSpacing(12)
        kopf.addWidget(self.hide_box)

        self.tree = GoalTree()
        self.tree.ticked.connect(self._abhaken)
        self.tree.renamed.connect(self._umbenennen)
        self.tree.edit_ended.connect(lambda: QTimer.singleShot(0, self, self._leere_weg))
        self.tree.note_wanted.connect(lambda: self.note.setFocus())
        self.tree.moved.connect(self._verschieben)
        self.tree.currentItemChanged.connect(lambda *_: self._gewaehlt())
        self.tree.itemExpanded.connect(lambda _z: self._spaeter.start())
        self.tree.itemCollapsed.connect(lambda _z: self._spaeter.start())
        self.tree.customContextMenuRequested.connect(self._kontextmenue)
        self.empty = QLabel(EMPTY)
        self.empty.setEnabled(False)

        self.note_title = QLabel()
        self.note_title.setWordWrap(True)
        self.note = QPlainTextEdit()
        self.note.setPlaceholderText("Notes for this goal")
        self.note.setTabChangesFocus(True)
        self.note.textChanged.connect(self._notiz)
        rechts = QWidget()
        seite = QVBoxLayout(rechts)
        seite.setContentsMargins(0, 0, 0, 0)
        seite.addWidget(self.note_title)
        seite.addWidget(self.note, 1)
        self.splitter = QSplitter()
        self.splitter.addWidget(self.tree)
        self.splitter.addWidget(rechts)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        self.splitter.setChildrenCollapsible(False)

        self.take_button = QPushButton("Take over a list ▾")
        self.take_button.setToolTip("Start with your list from another league. All its goals are open again.")
        self.add_button = QPushButton("+ Goal")
        self.sub_button = QPushButton("+ Sub-goal")
        self.color_button = QPushButton("Colour ▾")
        self.remove_button = QPushButton("Remove")
        self.back_button = QPushButton("Removed ▾")
        self.undo_button = QPushButton("Undo")
        self.status = QLabel()
        knoepfe = QHBoxLayout()
        for knopf, tooltip, was in (
                (self.add_button, "A new goal below the selected one (Enter)", self.add_goal),
                (self.sub_button, "A new goal inside the selected one (Shift+Enter)", self.add_sub_goal),
                (self.color_button, "The colour of the selected goal", None),
                (self.remove_button, "Take the selected goal off the list, with its sub-goals (Del).\n"
                                     "It stays under “Removed”.", self.remove),
                (self.back_button, "Bring back what you removed", None),
                (self.undo_button, "Undo the last change (Ctrl+Z)", self.undo),
                (self.take_button, "", None)):
            knopf.setAutoDefault(False)
            if tooltip:
                knopf.setToolTip(tooltip)
            if was is not None:
                knopf.clicked.connect(lambda _an=False, was=was: was())
            knoepfe.addWidget(knopf)
        self.color_button.clicked.connect(lambda: self._unter(self.color_button, self._farbmenue()))
        self.back_button.clicked.connect(lambda: self._unter(self.back_button, self.removed_menu()))
        self.take_button.clicked.connect(lambda: self._unter(self.take_button, self.take_menu()))
        knoepfe.addWidget(self.status, 1)

        aufbau = QVBoxLayout(self)
        aufbau.addLayout(kopf)
        aufbau.addWidget(self.empty, 1, Qt.AlignmentFlag.AlignCenter)
        aufbau.addWidget(self.splitter, 1)
        aufbau.addLayout(knoepfe)
        for taste, was in (("Return", self.add_goal), ("Enter", self.add_goal),
                           ("Shift+Return", self.add_sub_goal), ("Shift+Enter", self.add_sub_goal),
                           ("F2", self.rename), ("Space", self.toggle), ("Del", self.remove), ("Ctrl+Z", self.undo),
                           ("Ctrl+V", self.paste), ("Ctrl+C", self.copy)):
            # Nur im Baum: In der Notiz und beim Umbenennen gehören sie dem Textfeld.
            QShortcut(QKeySequence(taste), self.tree, was, context=Qt.ShortcutContext.WidgetShortcut)
        # Ohne Ziele ist der Baum nicht da; beide zugleich wären mehrdeutig.
        self._leer_tasten = [QShortcut(QKeySequence(taste), self, was) for taste, was in (
            ("Return", self.add_goal), ("Enter", self.add_goal), ("Ctrl+V", self.paste), ("Ctrl+Z", self.undo))]

        self._spaeter = QTimer(self, interval=SAVE_MS, singleShot=True)
        self._spaeter.timeout.connect(self.save)
        self.resize(900, 620)
        self.refresh()
        api.remember_window(self, "extras/bucket_list", self.splitter)
        self._timer = QTimer(self, interval=FOLLOW_MS)
        self._timer.timeout.connect(self._mitgehen)
        self._timer.start()

    # --- Laden und Speichern ------------------------------------------------ #

    def refresh(self) -> None:
        """Die Liste der gewählten Liga, neu gelesen nur, wenn es eine andere ist."""
        konto = self._account()
        self.tree.finish_editing()
        self.league_combo.fill([*store.leagues(konto), *self._leagues()])
        ort = konto, self.league_combo.league()
        if ort == self._ort:
            self._zeigen(self.tree.current_goal())
            return
        self._leere_weg()
        self.save()
        self._ort = ort
        self._zurueck = []
        board = store.load(*ort)
        self._lesbar = board is not None
        self.board = board or store.Board([], [])
        self._gespeichert = json.dumps(self.board.to_json())
        self.status.setText("" if self._lesbar else
                            "⚠ Your lists could not be read. Nothing is changed, see the log.")
        self.setWindowTitle(f"Bucket list — {ort[1]}" if ort[1] else "Bucket list")
        self._zeigen(None)

    def _mitgehen(self) -> None:
        if self.isVisible() and (self._account(), self.league_combo.league()) != self._ort:
            self.refresh()

    def save(self) -> None:
        self._spaeter.stop()
        if self._ort is None or not self._lesbar:
            return
        stand = json.dumps(self.board.to_json())
        if stand == self._gespeichert:
            return
        if store.save(*self._ort, self.board):
            self._gespeichert = stand
            self.status.setText("")
        else:
            self.status.setText("⚠ Your last change could not be saved.")

    def hideEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        """Auch beim Beenden von PoE-VIEW2, das sendet kein ``finished``."""
        self.tree.finish_editing()
        self._leere_weg()
        self.save()
        super().hideEvent(event)

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)

    def _merken(self) -> None:
        """Vor jeder Änderung: So sah es aus."""
        self._zurueck = [*self._zurueck, json.dumps(self.board.to_json())][-MAX_UNDO:]
        self._notiz_gemerkt = False

    def _geaendert(self, aktuell: g.Goal | None) -> None:
        self._zeigen(aktuell)
        self.save()

    # --- Zeigen ------------------------------------------------------------- #

    def _zeigen(self, aktuell: g.Goal | None) -> None:
        self.tree.show_goals(self.board.goals, aktuell, self.hide_box.isChecked())
        self._rahmen()
        self._gewaehlt()

    def _rahmen(self) -> None:
        """Alles um die Ziele herum."""
        leer = not self.board.goals
        self.empty.setVisible(leer and self._lesbar)
        self.splitter.setVisible(not leer or not self._lesbar)
        fertig, alle = g.count(self.board.goals)
        self.progress.setText(f"<b>{fertig} of {alle}</b> done" if alle else "")
        self.take_button.setVisible(leer and self._lesbar and bool(self._andere()))
        self.back_button.setVisible(bool(self.board.removed))
        self.undo_button.setEnabled(bool(self._zurueck))
        eltern = [z for z in _alle(self.board.goals) if z.children]
        self.expand_button.setVisible(bool(eltern))
        self.collapse_button.setVisible(bool(eltern))
        self.add_button.setEnabled(self._lesbar)
        for taste in self._leer_tasten:
            taste.setEnabled(leer)

    def _gewaehlt(self) -> None:
        ziel = self.tree.current_goal()
        for teil in (self.sub_button, self.color_button, self.remove_button, self.note):
            teil.setEnabled(ziel is not None)
        self._fuellt = True
        self.note_title.setText(f"<b>{_html(ziel.text)}</b>" if ziel else "")
        if self.note.toPlainText() != (ziel.note if ziel else ""):
            self.note.setPlainText(ziel.note if ziel else "")
        self._fuellt = False
        self._notiz_gemerkt = False

    def _ausblenden(self, an: bool) -> None:
        api.settings().setValue(_HIDE_KEY, "true" if an else "false")
        self.tree.repaint_goals(an)

    # --- Was man mit den Zielen macht ---------------------------------------- #

    def add_goal(self) -> None:
        self._neu(g.BELOW)

    def add_sub_goal(self) -> None:
        self._neu(g.ON)

    def _neu(self, wo: str) -> None:
        if not self._lesbar:
            return
        self.tree.finish_editing()
        self._leere_weg()
        self._merken()
        ziel, bei = g.Goal(), self.tree.current_goal()
        g.insert(self.board.goals, ziel, bei, wo)
        self._zeigen(ziel)
        self.tree.setFocus()
        self.tree.start_editing(ziel)

    def _leere_weg(self) -> None:
        """Ein neues Ziel ohne Namen war keins (Esc)."""
        leere = [z for z in _alle(self.board.goals) if not z.text.strip() and not z.children]
        if not leere:
            return
        for ziel in leere:
            liste, stelle = g.locate(self.board.goals, ziel)
            del liste[stelle]
        if self._zurueck and json.loads(self._zurueck[-1]) == self.board.to_json():
            self._zurueck.pop()
        self._geaendert(liste[max(0, stelle - 1)] if liste else None)

    def rename(self) -> None:
        if (ziel := self.tree.current_goal()) is not None:
            self.tree.start_editing(ziel)

    def _umbenennen(self, ziel: g.Goal, text: str) -> None:
        text = " ".join(text.split())
        if text and ziel.text and text != ziel.text:    # ein neues ist schon gemerkt
            self._merken()
        ziel.text = text or ziel.text
        self.tree.repaint_goals(self.hide_box.isChecked())
        self._rahmen()
        self._gewaehlt()
        if ziel.text:
            self.save()

    def _abhaken(self, ziel: g.Goal, fertig: bool) -> None:
        self._merken()
        g.set_done(ziel, fertig)
        self.tree.repaint_goals(self.hide_box.isChecked())
        self._rahmen()
        self.save()

    def fold_all(self, offen: bool, _an: bool = False) -> None:
        self.tree.finish_editing()
        self._leere_weg()
        aktuell = self.tree.current_goal()
        if not offen and (weg := _weg(self.board.goals, aktuell)):
            aktuell = self.board.goals[weg[0]]      # sonst wäre das gewählte nicht mehr zu sehen
        for ziel in _alle(self.board.goals):
            if ziel.children:
                ziel.expanded = offen
        self._geaendert(aktuell)

    def toggle(self) -> None:
        ziel = self.tree.current_goal()
        if ziel is not None and ziel.box:
            self._abhaken(ziel, g.state(ziel) != g.DONE)

    def _verschieben(self, ziel: g.Goal, wohin: g.Goal | None, wo: str) -> None:
        self._merken()
        if g.move(self.board.goals, ziel, wohin, wo):
            self._geaendert(ziel)
        else:
            self._zurueck.pop()

    def remove(self) -> None:
        ziel = self.tree.current_goal()
        if ziel is None:
            return
        self._merken()
        liste, stelle = g.locate(self.board.goals, ziel)
        del liste[stelle]
        self.board.removed.append(ziel)
        self._geaendert(liste[min(stelle, len(liste) - 1)] if liste else None)

    def bring_back(self, ziel: g.Goal) -> None:
        self._merken()
        self.board.removed.remove(ziel)
        self.board.goals.append(ziel)
        self._geaendert(ziel)

    def set_color(self, farbe: str) -> None:
        if (ziel := self.tree.current_goal()) is not None:
            self._merken()
            ziel.color = farbe
            self._geaendert(ziel)

    def set_box(self, box: bool) -> None:
        if (ziel := self.tree.current_goal()) is not None:
            self._merken()
            ziel.box = box
            self._geaendert(ziel)

    def undo(self) -> None:
        self.tree.finish_editing()
        if not self._zurueck:
            return
        weg = _weg(self.board.goals, self.tree.current_goal())
        zu = {pfad for pfad, ziel in _pfade(self.board.goals) if not ziel.expanded}
        self.board = store.board_from(json.loads(self._zurueck.pop()))
        for pfad, ziel in _pfade(self.board.goals):     # Auf- und Zuklappen ist keine Änderung
            ziel.expanded = pfad not in zu
        self._geaendert(_am_weg(self.board.goals, weg))

    def _notiz(self) -> None:
        ziel = self.tree.current_goal()
        if self._fuellt or ziel is None:
            return
        if not self._notiz_gemerkt:
            self._merken()
            self._notiz_gemerkt = True
            self.undo_button.setEnabled(True)
        ziel.note = self.note.toPlainText()
        self.tree.repaint_goals(self.hide_box.isChecked())
        self._spaeter.start()

    # --- Text hinein und heraus ---------------------------------------------- #

    def paste(self) -> None:
        """In das gewählte Ziel, ohne Auswahl ans Ende."""
        neue = g.parse(QApplication.clipboard().text())
        if not neue or not self._lesbar:
            return
        self._merken()
        ziel = self.tree.current_goal()
        for neu in neue:
            g.insert(self.board.goals, neu, ziel, g.ON if ziel else g.END)
        self._geaendert(ziel or neue[0])

    def copy(self) -> None:
        ziel = self.tree.current_goal()
        QApplication.clipboard().setText(g.to_text([ziel] if ziel else self.board.goals))

    def _andere(self) -> list[str]:
        return [n for n in store.leagues(self._ort[0]) if n != self._ort[1]]

    def take_over(self, liga: str) -> None:
        quelle = store.load(self._ort[0], liga)
        if quelle is None:
            return
        self._merken()
        self.board.goals.extend(map(g.fresh, quelle.goals))
        self._geaendert(None)

    # --- Menüs ---------------------------------------------------------------- #

    def _unter(self, knopf: QPushButton, menue: QMenu) -> None:
        menue.exec(knopf.mapToGlobal(knopf.rect().bottomLeft()))

    def _farbmenue(self, eltern: QMenu | None = None) -> QMenu:
        menue = QMenu("Colour", eltern or self)
        for farbe in g.COLORS:
            bild = QPixmap(16, 16)
            bild.fill(QColor(self.tree.tones[farbe]))
            menue.addAction(QIcon(bild), farbe.capitalize(), partial(self.set_color, farbe))
        menue.addSeparator()
        menue.addAction("No colour", partial(self.set_color, ""))
        return menue

    def removed_menu(self) -> QMenu:
        menue = QMenu(self)
        for ziel in reversed(self.board.removed[-MAX_REMOVED:]):
            menue.addAction(ziel.text.replace("&", "&&"), partial(self.bring_back, ziel))
        return menue

    def take_menu(self) -> QMenu:
        menue = QMenu(self)
        for liga in self._andere():
            _fertig, alle = g.count(store.load(self._ort[0], liga).goals)
            menue.addAction(f"{liga} ({alle} goal{'' if alle == 1 else 's'})", partial(self.take_over, liga))
        return menue

    def context_menu(self) -> QMenu:
        menue = QMenu(self)
        ziel = self.tree.current_goal()
        menue.addAction("New goal\tEnter", self.add_goal)
        if ziel is not None:
            menue.addAction("New sub-goal\tShift+Enter", self.add_sub_goal)
            menue.addAction("Rename\tF2", self.rename)
            menue.addMenu(self._farbmenue(menue))
            kaestchen = menue.addAction("Checkbox")
            kaestchen.setCheckable(True)
            kaestchen.setChecked(ziel.box)
            kaestchen.triggered.connect(self.set_box)
        if self.expand_button.isVisibleTo(self):
            menue.addSeparator()
            menue.addAction("Expand all", partial(self.fold_all, True))
            menue.addAction("Collapse all", partial(self.fold_all, False))
        menue.addSeparator()
        menue.addAction("Copy as text\tCtrl+C", self.copy)
        einfuegen = menue.addAction("Paste list into it\tCtrl+V" if ziel else "Paste list\tCtrl+V", self.paste)
        einfuegen.setEnabled(bool(QApplication.clipboard().text().strip()))
        if ziel is not None:
            menue.addSeparator()
            menue.addAction("Remove\tDel", self.remove)
        return menue

    def _kontextmenue(self, punkt) -> None:
        if self.tree.itemAt(punkt) is None:
            self.tree.setCurrentItem(None)
        self.context_menu().exec(self.tree.viewport().mapToGlobal(punkt))


def _html(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;")


def _alle(ziele: list[g.Goal]) -> list[g.Goal]:
    return [z for ziel in ziele for z in (ziel, *_alle(ziel.children))]


def _pfade(ziele: list[g.Goal], davor: tuple[str, ...] = ()) -> list[tuple[tuple[str, ...], g.Goal]]:
    """Jedes Ziel mit den Namen von oben bis zu ihm."""
    return [p for z in ziele for p in (((*davor, z.text), z), *_pfade(z.children, (*davor, z.text)))]


def _weg(ziele: list[g.Goal], ziel: g.Goal | None) -> list[int]:
    """Die Stellen von oben nach unten, damit nach dem Zurücknehmen dasselbe
    Ziel gewählt bleibt."""
    for i, z in enumerate(ziele):
        if z is ziel:
            return [i]
        if rest := _weg(z.children, ziel):
            return [i, *rest]
    return []


def _am_weg(ziele: list[g.Goal], weg: list[int]) -> g.Goal | None:
    ziel = None
    for i in weg:
        if i >= len(ziele):
            break
        ziel, ziele = ziele[i], ziele[i].children
    return ziel
