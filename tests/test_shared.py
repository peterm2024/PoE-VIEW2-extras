"""Was mehrere Module brauchen, ``src/shared`` (§4.106): Ablage je Liga, Auswahl
der Liga, Zahlen mit blassen oder zusammenklebenden Ziffern."""

import pytest
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from poe_view.services.digit_patterns import PATTERNS
from pvx_kingsmarch.shared import league_file
from pvx_kingsmarch.shared import number_reading as nr
from pvx_kingsmarch.shared.league_choice import LeagueChoice

NAME, KONTO = "probe", "TestAccount#1234"


def test_each_league_keeps_what_the_others_do_not_touch() -> None:
    assert league_file.load(NAME, KONTO, "A") == {} and league_file.leagues(NAME, KONTO) == []
    assert league_file.put(NAME, KONTO, "A", {"eins": 1, "zwei": 2})
    assert league_file.put(NAME, KONTO, "B", {"eins": 3})
    assert league_file.put(NAME, KONTO, "A", {"zwei": 4})
    assert league_file.load(NAME, KONTO, "A") == {"eins": 1, "zwei": 4}
    assert league_file.load(NAME, KONTO, "B") == {"eins": 3}
    assert league_file.leagues(NAME, KONTO) == ["A", "B"]
    assert league_file.load(NAME, "Other#1", "A") == {}


@pytest.mark.parametrize("inhalt", ["{halb", "[1]"])
def test_an_unreadable_file_is_never_overwritten(inhalt) -> None:
    league_file.put(NAME, KONTO, "A", {"eins": 1})
    pfad = league_file.path(NAME, KONTO)
    pfad.write_text(inhalt, encoding="utf-8")
    assert league_file.leagues(NAME, KONTO) is None and league_file.load(NAME, KONTO, "A") == {}
    assert not league_file.put(NAME, KONTO, "A", {"eins": 2})
    assert pfad.read_text(encoding="utf-8") == inhalt


def test_a_failed_write_is_reported(monkeypatch) -> None:
    monkeypatch.setattr(league_file, "write_json", lambda *a: (_ for _ in ()).throw(OSError()))
    assert not league_file.put(NAME, KONTO, "A", {"eins": 1})


@pytest.fixture
def auswahl(qapp):
    stand = {"liga": "Covens"}
    fenster, schild = QWidget(), QLabel("League:")
    box = LeagueChoice(lambda: stand["liga"], schild)
    aufbau = QVBoxLayout(fenster)
    aufbau.addWidget(schild)
    aufbau.addWidget(box)
    box.stand, box.fenster, box.schild = stand, fenster, schild
    return box


def _texte(box: LeagueChoice) -> list[str]:
    return [box.itemText(i) for i in range(box.count())]


def test_the_league_being_played_comes_first_and_is_followed(auswahl) -> None:
    gemeldet = []
    auswahl.currentIndexChanged.connect(gemeldet.append)
    auswahl.fill(["Allflame", "Covens", "Allflame", "Standard"])
    assert _texte(auswahl) == ["Covens", "Allflame", "Standard"] and auswahl.league() == "Covens"
    auswahl.stand["liga"] = "Standard"
    assert auswahl.league() == "Standard"
    auswahl.fill(["Allflame", "Covens", "Standard"])
    assert _texte(auswahl) == ["Standard", "Allflame", "Covens"] and gemeldet == []


def test_a_chosen_league_stays_until_it_is_gone(auswahl) -> None:
    auswahl.fill(["Allflame", "Standard"])
    auswahl.setCurrentIndex(2)
    auswahl.stand["liga"] = "Next"
    auswahl.fill(["Allflame", "Covens", "Standard"])
    assert auswahl.league() == "Standard" and auswahl.currentIndex() == 3
    auswahl.fill(["Allflame"])
    assert auswahl.league() == "Next"


def test_with_one_league_there_is_nothing_to_choose(auswahl) -> None:
    auswahl.fill([])
    assert auswahl.isHidden() and auswahl.schild.isHidden()
    auswahl.fill(["Standard"])
    assert not auswahl.isHidden() and not auswahl.schild.isHidden()
    auswahl.stand["liga"] = ""
    auswahl.fill(["?"], "All leagues", {"?": "Unknown league"})
    assert _texte(auswahl) == ["All leagues", "Unknown league"] and auswahl.league() == ""
    auswahl.setCurrentIndex(1)
    assert auswahl.league() == "?"


def _muster(ziffer: str, hoehe: int = 17) -> list[list[int]]:
    """Das Muster der Ziffer, dessen Höhe ``hoehe`` am nächsten kommt."""
    breite, zeilen = min(PATTERNS[ziffer], key=lambda m: abs(len(m[1]) - hoehe))
    return [[(z >> (breite - 1 - i)) & 1 for i in range(breite)] for z in zeilen]


def _fleck(*zeichen: list[list[int]], abstand: int = -1) -> list[tuple[int, int]]:
    """Ziffern nebeneinander; bei ``abstand`` -1 berühren sie sich."""
    punkte, x = set(), 0
    for g in zeichen:
        punkte |= {(x + dx, dy) for dy, zeile in enumerate(g) for dx, an in enumerate(zeile) if an}
        x += len(g[0]) + abstand
    return sorted(punkte)


def test_touching_digits_are_taken_apart() -> None:
    assert nr.read_blob(_fleck(_muster("5")), 5) == "5"
    for text in ("58", "00", "207"):
        assert nr.read_blob(_fleck(*map(_muster, text)), 5) == text
    klecks = [(x, y) for x in range(30) for y in range(17)]
    assert nr.read_blob(klecks, 5) is None


def _feld(*staerken: int) -> list[list[int]]:
    """Je Stärke eine Säule von 3 x 12 Pixeln."""
    zeilen = [[0] * (6 * len(staerken) + 4) for _ in range(16)]
    for i, s in enumerate(staerken):
        for y in range(2, 14):
            zeilen[y][4 + 6 * i:7 + 6 * i] = [s] * 3
    return zeilen


def test_a_reading_counts_when_two_thresholds_agree() -> None:
    def lies(*werte):
        rest = iter(werte)
        return nr.agreed(_feld(200), (.5,) * len(werte), lambda _f: next(rest), 50, 2, 10)
    assert [lies(5), lies(5, None, 7), lies(None, None), lies(5, None, 7, 7)] == [None, None, None, 7]
    assert nr.agreed(_feld(40), (.5, .5), len, 50, 2, 10) is None       # nur ein Schatten
    assert nr.agreed([], (.5, .5), len, 50, 2, 10) is None


def test_a_pale_first_digit_is_not_dropped() -> None:
    """Aus 310 mit blasser 3 wurde beim Bau eine 10."""
    assert nr.agreed(_feld(200, 200), (.3, .5, .6), len, 50, 2, 10) == 2
    assert nr.agreed(_feld(80, 200), (.3, .5, .6), len, 50, 2, 10) is None
    assert nr.agreed(_feld(80, 200), (.3, .5, .6), len, 50, 2, 13) == 1     # zu niedrig für eine Ziffer


def test_specks_do_not_reach_the_reader() -> None:
    feld = _feld(200)
    feld[0][0] = 200
    assert nr.agreed(feld, (.5, .6), lambda f: [len(x) for x in f], 50, 2, 10) == [36]
