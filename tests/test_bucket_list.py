"""Bucket list (ARCHITEKTUR §4.105): zählen, Text lesen, speichern, Fenster."""

from __future__ import annotations

import json

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt
from PySide6.QtGui import QColor, QDragMoveEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView, QApplication

from poe_view.extras import api
from pvx_bucket_list import goals as g
from pvx_bucket_list import store
from pvx_bucket_list.goals import Goal
from pvx_bucket_list.shared import league_file
from pvx_bucket_list.tree import COUNT_COL, GOAL_COL, NOTE_COL, TONES
from pvx_bucket_list.window import BucketWindow

KONTO, LIGA = "TestAccount#1234", "Covens"
NOTIZEN = """o Farm Shaper Shield
x Farm Elder Helmet
o Farm Timeless Splinter:
    x Maraketh
    o Templar
\to Vaal

x Cloak of Flame"""


def _liste(*ziele: Goal) -> list[Goal]:
    return list(ziele)


def _namen(ziele: list[Goal]) -> list:
    return [(z.text, _namen(z.children)) if z.children else z.text for z in ziele]


# --- Zählen und verschieben -------------------------------------------------- #

def test_only_the_lowest_goals_count() -> None:
    splitter = Goal("Splinters", children=[Goal("Vaal", done=True), Goal("Karui")])
    endgame = Goal("Endgame", children=[splitter, Goal("just a note", box=False)])
    assert g.count([endgame, Goal("Maps", done=True)]) == (2, 3)
    assert g.state(endgame) == g.PART
    g.set_done(endgame, True)
    assert g.state(endgame) == g.DONE and g.count([endgame]) == (2, 2)
    splitter.children.append(Goal("Templar"))               # wieder etwas zu tun
    assert g.state(endgame) == g.PART


def test_a_goal_whose_lines_are_only_notes_is_ticked_itself() -> None:
    ziel = Goal("Heist", children=[Goal("iLvl 82+", box=False)])
    g.set_done(ziel, True)
    assert g.state(ziel) == g.DONE and g.count([ziel]) == (1, 1)
    assert g.count([Goal("only a heading", box=False)]) == (0, 0)


def test_a_goal_moves_with_its_sub_goals_but_never_into_itself() -> None:
    a, b, c = Goal("a", children=[Goal("a1")]), Goal("b"), Goal("c")
    ziele = _liste(a, b, c)
    assert not g.move(ziele, a, a.children[0], g.ON) and not g.move(ziele, a, a, g.BELOW)
    assert _namen(ziele) == [("a", ["a1"]), "b", "c"]
    assert g.move(ziele, a, c, g.BELOW) and _namen(ziele) == ["b", "c", ("a", ["a1"])]
    assert g.move(ziele, a, b, g.ON) and _namen(ziele) == [("b", [("a", ["a1"])]), "c"]
    assert g.move(ziele, c, a, g.ABOVE) and _namen(ziele) == [("b", ["c", ("a", ["a1"])])]
    assert g.move(ziele, a.children[0], None, g.END) and _namen(ziele) == [("b", ["c", "a"]), "a1"]


# --- Text -------------------------------------------------------------------- #

def test_lists_from_elsewhere_keep_their_ticks_and_levels() -> None:
    ziele = g.parse(NOTIZEN)
    assert _namen(ziele) == ["Farm Shaper Shield", "Farm Elder Helmet",
                             ("Farm Timeless Splinter:", ["Maraketh", "Templar", "Vaal"]), "Cloak of Flame"]
    assert g.count(ziele) == (3, 6)
    assert _namen(g.parse(g.to_text(ziele))) == _namen(ziele) and g.count(g.parse(g.to_text(ziele))) == (3, 6)


def test_the_usual_ways_to_write_a_checkbox() -> None:
    ziele = g.parse("- [x] one\n* [ ] two\n[] three\nX four\n")
    assert [(z.text, z.done) for z in ziele] == [("one", True), ("two", False), ("three", False), ("four", True)]


def test_lines_without_a_sign_are_goals_or_headings_if_others_have_one() -> None:
    assert [(z.text, z.box) for z in g.parse("- Maps\nOnslaught\n+1 to Level\n-> Karst")] == [
        ("Maps", True), ("Onslaught", True), ("+1 to Level", True), ("-> Karst", True)]
    ueber, = g.parse("Conquerors\n  x Baran\n  o Drox")
    assert not ueber.box and g.count([ueber]) == (1, 2)
    assert g.parse("  \n\n") == []


# --- Speichern ---------------------------------------------------------------- #

def test_every_league_keeps_its_own_list() -> None:
    ziel = Goal("Maps", True, "Notiz\nzwei", "green", False, False, [Goal("Port")])
    assert store.save(KONTO, LIGA, store.Board([ziel], [Goal("weg")]))
    assert store.save(KONTO, "Standard", store.Board([Goal("x")], []))
    board = store.load(KONTO, LIGA)
    assert g.to_json(board.goals[0]) == g.to_json(ziel) and board.removed[0].text == "weg"
    assert store.load(KONTO, "Neu") == ([], []) and store.load("Other#1", LIGA) == ([], [])
    assert store.leagues(KONTO) == ["Standard", LIGA]


@pytest.mark.parametrize("inhalt", ["{kaputt", '{"Covens": {"goals": [{"note": "ohne Text"}]}}',
                                    '{"Covens": {"goals": [7]}}'])
def test_a_damaged_file_is_left_alone(qapp, inhalt) -> None:
    pfad = league_file.path(store.FILE, KONTO)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(inhalt, encoding="utf-8")
    w = BucketWindow(lambda: KONTO, lambda: LIGA)
    assert "could not be read" in w.status.text() and not w.add_button.isEnabled()
    w.add_goal()
    w.paste()
    w.board.goals.append(Goal("trotzdem"))
    w.save()
    w.close()
    assert pfad.read_text(encoding="utf-8") == inhalt


# --- Das Fenster -------------------------------------------------------------- #

@pytest.fixture
def welt():
    return {"league": LIGA, "account": KONTO}


@pytest.fixture
def fenster(qapp, welt):
    offen = []

    def auf(text: str = "") -> BucketWindow:
        if text:
            store.save(KONTO, LIGA, store.Board(g.parse(text), []))
        w = BucketWindow(lambda: welt["account"], lambda: welt["league"])
        w.show()
        qapp.processEvents()
        offen.append(w)
        return w
    yield auf
    for w in offen:
        w.close()


def _tippe(w: BucketWindow, text: str, ende=Qt.Key.Key_Return) -> None:
    feld = w.tree.editor()
    assert feld is not None
    feld.setText(text)
    QTest.keyClick(feld, ende)
    QApplication.processEvents()


def _gespeichert(liga: str = LIGA) -> list:
    return _namen(store.load(KONTO, liga).goals)


def _waehle(w: BucketWindow, *stellen: int) -> Goal:
    ziele = w.board.goals
    for i in stellen:
        ziel, ziele = ziele[i], ziele[i].children
    w.tree.setCurrentItem(w.tree.item_of(ziel))
    return ziel


def test_goals_are_typed_in_one_after_the_other(fenster) -> None:
    w = fenster()
    assert w.empty.isVisible() and not w.splitter.isVisible()
    w.add_button.click()
    _tippe(w, "  Maps ")
    QTest.keyClick(w.tree, Qt.Key.Key_Return)
    _tippe(w, "Endgame")
    QTest.keyClick(w.tree, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
    _tippe(w, "The Shaper")
    assert _gespeichert() == ["Maps", ("Endgame", ["The Shaper"])] and not w.empty.isVisible()
    assert w.progress.text() == "<b>0 of 2</b> done"


def test_a_goal_without_a_name_was_none(fenster) -> None:
    w = fenster("o Maps")
    _waehle(w, 0)
    w.add_goal()
    _tippe(w, "halb getippt", Qt.Key.Key_Escape)
    assert _namen(w.board.goals) == ["Maps"] == _gespeichert() and not w.undo_button.isEnabled()
    w.rename()
    _tippe(w, "   ")
    assert _namen(w.board.goals) == ["Maps"] and w.tree.topLevelItem(0).text(GOAL_COL) == "Maps"


def test_what_is_being_typed_survives_the_next_button(fenster) -> None:
    w = fenster("o Maps")
    _waehle(w, 0)
    w.add_goal()
    w.tree.editor().setText("Bosses")
    w.add_goal()
    _tippe(w, "Delve")
    assert _gespeichert() == ["Maps", "Bosses", "Delve"]


def test_ticking_counts_strikes_and_saves(fenster) -> None:
    w = fenster(NOTIZEN)
    splitter = w.tree.topLevelItem(2)
    assert splitter.text(COUNT_COL) == "1/3" and splitter.checkState(GOAL_COL) == Qt.CheckState.PartiallyChecked
    splitter.child(1).setCheckState(GOAL_COL, Qt.CheckState.Checked)
    assert splitter.text(COUNT_COL) == "2/3" and w.progress.text() == "<b>4 of 6</b> done"
    assert splitter.child(1).font(GOAL_COL).strikeOut() and not splitter.font(GOAL_COL).strikeOut()
    splitter.setCheckState(GOAL_COL, Qt.CheckState.Checked)
    assert splitter.child(2).checkState(GOAL_COL) == Qt.CheckState.Checked and splitter.font(GOAL_COL).strikeOut()
    assert g.count(store.load(KONTO, LIGA).goals) == (5, 6)
    _waehle(w, 2, 0)
    QTest.keyClick(w.tree, Qt.Key.Key_Space)
    assert splitter.text(COUNT_COL) == "2/3"


def test_done_goals_can_be_hidden_and_that_is_remembered(fenster) -> None:
    w = fenster(NOTIZEN)
    w.hide_box.setChecked(True)
    assert [w.tree.topLevelItem(i).isHidden() for i in range(4)] == [False, True, False, True]
    w.close()
    w = fenster()
    assert w.hide_box.isChecked() and w.tree.topLevelItem(1).isHidden()
    _waehle(w, 0)
    w.toggle()
    assert w.tree.topLevelItem(0).isHidden()


def test_a_removed_goal_can_come_back_even_after_closing(fenster) -> None:
    w = fenster(NOTIZEN)
    assert not w.back_button.isVisible()
    _waehle(w, 2)
    QTest.keyClick(w.tree, Qt.Key.Key_Delete)
    assert len(_gespeichert()) == 3 and w.tree.current_goal().text == "Cloak of Flame"
    w.close()
    w = fenster()
    assert w.back_button.isVisible()
    eintrag, = w.removed_menu().actions()
    eintrag.trigger()
    assert _gespeichert()[-1] == ("Farm Timeless Splinter:", ["Maraketh", "Templar", "Vaal"])
    assert not w.back_button.isVisible()


def test_every_change_can_be_undone(fenster, qapp) -> None:
    w = fenster(NOTIZEN)
    vorher = json.dumps(w.board.to_json())
    ziel = _waehle(w, 2, 1)
    w.toggle()
    w.set_color("red")
    w.set_box(False)
    w.note.setPlainText("Legion")
    w.note.setPlainText("Legion in Maps")           # eine Änderung, nicht zwei
    w.rename()
    _tippe(w, "Templer")
    w.tree.moved.emit(w.tree.current_goal(), None, g.END)
    w.remove()
    assert ziel.note == "Legion in Maps"
    schritte = 0
    while w.undo_button.isEnabled():
        w.undo_button.click()
        schritte += 1
    assert schritte == 7 and json.dumps(w.board.to_json()) == vorher
    assert w.tree.topLevelItem(2).child(1).text(GOAL_COL) == "Templar"


def test_undo_keeps_the_goal_selected(fenster) -> None:
    w = fenster(NOTIZEN)
    _waehle(w, 2, 1)
    w.toggle()
    QTest.keyClick(w.tree, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert w.tree.current_goal().text == "Templar" and not w.tree.current_goal().done


def test_a_note_belongs_to_its_goal_and_is_saved_on_closing(fenster) -> None:
    w = fenster("o Heist\no Maps")
    _waehle(w, 0)
    w.note.setPlainText("Cloak: iLvl 82+\n<b>")
    assert w.tree.topLevelItem(0).text(NOTE_COL) == "📝"
    _waehle(w, 1)
    assert w.note.toPlainText() == "" and w.note_title.text() == "<b>Maps</b>"
    _waehle(w, 0)
    assert w.note.toPlainText() == "Cloak: iLvl 82+\n<b>"
    w.hide()
    assert store.load(KONTO, LIGA).goals[0].note == "Cloak: iLvl 82+\n<b>"


def test_colours_and_headings(fenster) -> None:
    w = fenster("o Delve\nx Maps")
    _waehle(w, 0)
    w.set_color("yellow")
    zeile = w.tree.topLevelItem(0)
    assert zeile.foreground(GOAL_COL).color() == QColor(w.tree.tones["yellow"])
    assert w.tree.topLevelItem(1).foreground(GOAL_COL).color() == QColor(w.tree.tones["grey"])
    w.set_box(False)
    zeile = w.tree.topLevelItem(0)
    assert zeile.data(GOAL_COL, Qt.ItemDataRole.CheckStateRole) is None
    assert w.progress.text() == "<b>1 of 1</b> done"
    assert set(TONES[True]) == set(TONES[False]) == set(g.COLORS)


def _ziehe(w: BucketWindow, quelle: tuple, ziel: tuple, anteil: float) -> None:
    """Auf ``anteil`` der Höhe der Zielzeile loslassen."""
    _waehle(w, *quelle)
    z = w.board.goals
    for i in ziel:
        wohin, z = z[i], z[i].children
    rand = w.tree.visualItemRect(w.tree.item_of(wohin))
    punkt = QPointF(rand.left() + 30, rand.top() + rand.height() * anteil)
    daten = w.tree.mimeData([w.tree.currentItem()])
    assert isinstance(daten, QMimeData)
    was = Qt.DropAction.MoveAction, daten, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    # Sonst verlangt Qt als Quelle den Baum selbst, und die gibt es nur bei echter Maus.
    w.tree.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
    w.tree.dragMoveEvent(QDragMoveEvent(punkt.toPoint(), *was))
    fallen = QDropEvent(punkt, *was)
    w.tree.dropEvent(fallen)
    assert fallen.dropAction() != Qt.DropAction.MoveAction      # sonst nähme Qt die Zeile weg
    QApplication.processEvents()


def test_dragging_moves_a_goal_to_the_line_or_into_another(fenster) -> None:
    w = fenster("o a\no b\n  o b1\no c")
    _ziehe(w, (0,), (2,), .95)
    assert _gespeichert() == [("b", ["b1"]), "c", "a"]
    _ziehe(w, (1,), (2,), .5)
    assert _gespeichert() == [("b", ["b1"]), ("a", ["c"])]
    _ziehe(w, (1,), (0,), .05)
    assert _gespeichert() == [("a", ["c"]), ("b", ["b1"])]
    _ziehe(w, (0, 0), (1,), .95)                # der Strich über dem ersten Unterziel
    assert _gespeichert() == ["a", ("b", ["c", "b1"])]
    _ziehe(w, (1,), (1, 0), .5)                 # in sich selbst
    assert _gespeichert() == ["a", ("b", ["c", "b1"])]
    assert w.tree.topLevelItemCount() == 2 and w.tree.topLevelItem(1).childCount() == 2


def test_a_double_click_renames_but_not_on_the_checkbox(fenster) -> None:
    w = fenster("o Maps")
    rand = w.tree.visualItemRect(w.tree.topLevelItem(0))
    mitte = rand.center().y()

    def doppelt(x: int) -> bool:
        punkt = rand.topLeft()
        punkt.setX(x)
        punkt.setY(mitte)
        QTest.mouseDClick(w.tree.viewport(), Qt.MouseButton.LeftButton, pos=punkt)
        return w.tree.editor() is not None
    assert not doppelt(rand.left() + 8)
    assert doppelt(rand.left() + 40)


def test_a_list_is_pasted_into_the_selected_goal(fenster, qapp) -> None:
    w = fenster()
    QApplication.clipboard().setText(NOTIZEN)
    QTest.keyClick(w, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert len(_gespeichert()) == 4
    _waehle(w, 0)
    QApplication.clipboard().setText("o Hydra\nx Minotaur")
    QTest.keyClick(w.tree, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert _gespeichert()[0] == ("Farm Shaper Shield", ["Hydra", "Minotaur"])
    QTest.keyClick(w.tree, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert QApplication.clipboard().text() == "o Farm Shaper Shield\n  o Hydra\n  x Minotaur"


def test_the_list_follows_the_league_being_played(fenster, welt) -> None:
    w = fenster("o Maps")
    _waehle(w, 0)
    w.note.setPlainText("noch nicht gespeichert")
    welt["league"] = "Next"
    w._mitgehen()
    assert w.windowTitle() == "Bucket list — Next" and w.board.goals == [] and not w.undo_button.isEnabled()
    assert store.load(KONTO, LIGA).goals[0].note == "noch nicht gespeichert"
    assert store.load(KONTO, "Next").goals == []
    w.league_combo.setCurrentIndex(1)
    assert _namen(w.board.goals) == ["Maps"]
    welt["league"] = "Third"
    w._mitgehen()                                           # selbst gewählt: bleibt
    assert _namen(w.board.goals) == ["Maps"]


def test_a_new_league_can_start_with_an_old_list(fenster, welt) -> None:
    w = fenster(NOTIZEN)
    _waehle(w, 1)
    w.set_color("red")
    assert not w.take_button.isVisible()
    welt["league"] = "Next"
    w.refresh()
    assert w.take_button.isVisible()
    eintrag, = w.take_menu().actions()
    assert eintrag.text() == "Covens (6 goals)"
    eintrag.trigger()
    assert _gespeichert("Next") == _gespeichert() and g.count(store.load(KONTO, "Next").goals) == (0, 6)
    assert store.load(KONTO, "Next").goals[1].color == "red" and g.count(store.load(KONTO, LIGA).goals) == (3, 6)
    assert not w.take_button.isVisible()


def test_a_failed_save_is_said(fenster, monkeypatch) -> None:
    w = fenster("o Maps")
    _waehle(w, 0)
    with monkeypatch.context() as kaputt:       # kein undo(): Das nähme auch den Schutz zurück
        kaputt.setattr(league_file, "write_json", lambda *a: (_ for _ in ()).throw(OSError()))
        w.toggle()
        assert "could not be saved" in w.status.text()
    w.toggle()
    w.toggle()
    assert w.status.text() == "" and store.load(KONTO, LIGA).goals[0].done


def test_everything_folds_and_unfolds_at_once(fenster) -> None:
    w = fenster("o Endgame\n  o Splinters\n    o Vaal\no Maps")
    endgame = w.tree.topLevelItem(0)
    assert endgame.isExpanded() and endgame.child(0).isExpanded()
    _waehle(w, 0, 0, 0)
    w.collapse_button.click()
    endgame = w.tree.topLevelItem(0)
    assert not endgame.isExpanded() and not endgame.child(0).isExpanded()
    assert w.tree.current_goal().text == "Endgame" and not w.undo_button.isEnabled()
    w.close()
    w = fenster()
    assert not w.tree.topLevelItem(0).isExpanded()
    w.expand_button.click()
    endgame = w.tree.topLevelItem(0)
    assert endgame.isExpanded() and endgame.child(0).isExpanded()
    assert {"Expand all", "Collapse all"} <= {a.text() for a in w.context_menu().actions()}


def test_undo_does_not_unfold_anything(fenster) -> None:
    w = fenster("o Endgame\n  o Vaal\no Maps")
    _waehle(w, 1)
    w.toggle()
    w.fold_all(False)
    w.undo()
    assert not w.board.goals[1].done and not w.tree.topLevelItem(0).isExpanded()


def test_without_sub_goals_there_is_nothing_to_fold(fenster) -> None:
    w = fenster("o Maps")
    assert not w.expand_button.isVisible() and not w.collapse_button.isVisible()
    assert "Expand all" not in {a.text() for a in w.context_menu().actions()}


def test_folded_goals_stay_folded(fenster) -> None:
    w = fenster(NOTIZEN)
    w.tree.topLevelItem(2).setExpanded(False)
    w.close()
    assert not fenster().tree.topLevelItem(2).isExpanded()


def test_the_window_closes_with_the_program_without_losing_a_note(hauptfenster) -> None:
    import pvx_bucket_list
    win = hauptfenster(pvx_bucket_list.EXTRA)
    win._extra_actions["bucket_list"].trigger()
    w = pvx_bucket_list.current_window()
    w.board.goals.append(Goal("Maps"))
    w._zeigen(w.board.goals[0])
    w.note.setPlainText("zuletzt getippt")
    konto, liga = w._ort
    win.close()
    assert store.load(konto, liga).goals[0].note == "zuletzt getippt"
    assert api.settings().value("extras/bucket_list/geometry")
