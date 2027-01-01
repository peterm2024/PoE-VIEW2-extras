"""Die Wünsche der Häfen lesen, merken und zeigen (§4.97).

Peters Bilder liegen nicht im Repo: Die Zahlen zeichnet ``_hafen`` aus den
Vorlagen des Ziffernlesers, die Wörter "erkennt" ein nachgemachter Leser.
Was eine Ware bringt, ist hier wie überall ERFUNDEN."""

from __future__ import annotations

from datetime import datetime

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from poe_view.extras.api import Word
from pvx_kingsmarch import ports, shipping
from pvx_kingsmarch.ports import Port, Wish
from pvx_kingsmarch.shared import league_file
from pvx_kingsmarch.shipping import AT_SEA, BACK, Voyage
from tests.test_kingsmarch_recruits import PAPIER, _grau, _muster

KONTO, LIGA = "TestAccount#1234", "Covens"
T0 = datetime(2026, 12, 27, 22, 55)
X, Y = 1000, 300                    # hier steht "Favoured"
GRUEN = QColor(20, 95, 20)
WARE = [("Corn", 0, 70000, 80), ("Bismuth", 0, 280000, 60), ("Orgourd", 357, 24000, 100)]


def _breit(zahl: int) -> int:
    return sum(_muster(z)[0] + 1 for z in str(zahl)) + (3 if zahl > 999 else 0)


def _schreibe(maler: QPainter, zahl: int, x: int, y: int, farbe: QColor) -> int:
    text = str(zahl)
    for i, z in enumerate(text):
        breite, zeilen = _muster(z)
        for j, bits in enumerate(zeilen):
            for k in range(breite):
                if bits >> (breite - 1 - k) & 1:
                    maler.fillRect(x + k, y + j, 1, 1, farbe)
        x += breite + 1
        if len(text) - i == 4:
            maler.fillRect(x, y + 11, 2, 2, farbe)
            x += 3
    return x


def _hafen(waren=WARE, prozent: bool = True, bonus_farbe: QColor = GRUEN) -> QImage:
    bild = QImage(2560, 1440, QImage.Format.Format_RGB32)
    bild.fill(_grau(PAPIER))
    maler = QPainter(bild)
    schwarz = _grau(20)
    for ab, (_ware, da, soll, bonus) in zip((42, 87, 132), waren):
        y = Y + ab                      # mittig wie im Spiel
        x = X + 214 - (_breit(da) + _breit(soll) + _breit(bonus) + 36) // 2
        x = _schreibe(maler, da, x, y, schwarz)
        maler.fillRect(x + 1, y - 2, 2, 18, schwarz)            # der Schrägstrich
        x = _schreibe(maler, soll, x + 5, y, schwarz) + 6
        maler.fillRect(x, y + 6, 8, 2, GRUEN)                   # das Plus
        maler.fillRect(x + 3, y + 3, 2, 8, GRUEN)
        x = _schreibe(maler, bonus, x + 10, y, bonus_farbe)
        if prozent:
            maler.fillRect(x + 1, y, 13, 13, GRUEN)
    maler.end()
    return bild


def _leser(hafen="Pondium", waren=("Corn", "Bismuth", "Orgourd"), nur_im_ausschnitt=()):
    """Wie Windows' Texterkennung: Wörter mit ihrem Ort im übergebenen Bild."""
    def lesen(bild: QImage) -> list[Word]:
        ganz = bild.width() > 1000
        dx, dy = (0, 0) if ganz else (X - 143, Y - 100)
        woerter = [(hafen, X + 20, Y - 80), ("Favoured", X, Y), ("Resources", X + 90, Y),
                   ("Favoured", X + 40, Y + 210)]
        woerter += [(t, X + 5 + 60 * i, Y + ab) for ab, ware in zip((42, 87, 132), waren)
                    for i, t in enumerate(ware.split())]
        return [Word(t, x - dx, y - dy, 50, 16) for t, x, y in woerter
                if t and not (ganz and t in nur_im_ausschnitt)]
    return lesen


def test_name_goods_amounts_and_bonus_are_read() -> None:
    fund = ports.read_port(_hafen(), _leser(), T0)
    assert fund.port == Port("Pondium", tuple(Wish(*w) for w in WARE), T0)
    assert fund.complete
    assert (fund.box, fund.note) == (QRect(857, 200, 465, 372), QRect(857, 576, 465, 92))


def test_the_amounts_are_read_from_a_smaller_picture_too() -> None:
    klein = _hafen().scaledToHeight(1200, Qt.TransformationMode.SmoothTransformation)
    wuensche = ports.read_port(klein, _leser(), T0).port.wishes
    assert [w[:3] for w in wuensche] == [w[:3] for w in WARE]
    # Das dünn gezeichnete Prozentzeichen zerfällt in Punkte; falsch ist kein Bonus.
    assert all(w.bonus in (None, soll[3]) for w, soll in zip(wuensche, WARE))


def test_no_port_under_the_mouse() -> None:
    assert ports.read_port(_hafen(), lambda bild: []) is None
    assert ports.read_port(_hafen(), _leser(hafen="Somewhere")) is None

    def kaputt(_bild):
        raise OSError("keine Sprache installiert")
    assert ports.read_port(_hafen(), kaputt) is None


def test_without_text_recognition_nothing_is_tried(monkeypatch) -> None:
    monkeypatch.setattr(ports.api, "can_read_text", lambda: False)
    monkeypatch.setattr(ports.api, "recognize", lambda bild: pytest.fail("gelesen"))
    assert ports.read_port(_hafen()) is None


def test_slightly_misread_words_and_words_missing_at_first() -> None:
    fund = ports.read_port(_hafen(), _leser("Pondlum", ("Corn", "Blsmuth", "Orgourd"),
                                            nur_im_ausschnitt=("Pondlum", "Corn")), T0)
    assert fund.port.name == "Pondium" and fund.complete
    assert [w.good for w in fund.port.wishes] == ["Corn", "Bismuth", "Orgourd"]


def test_two_wishes_are_complete_but_a_nameless_row_is_not() -> None:
    zwei = ports.read_port(_hafen(WARE[:2]), _leser(waren=("Corn", "Bismuth")), T0)
    assert zwei.complete and len(zwei.port.wishes) == 2
    namenlos = ports.read_port(_hafen(), _leser(waren=("Corn", "Bismuth", "")), T0)
    assert not namenlos.complete and len(namenlos.port.wishes) == 2


def test_a_doubtful_number_stays_empty_and_spoils_no_other() -> None:
    bild = _hafen()
    maler = QPainter(bild)
    maler.fillRect(X + 150, Y + 42 + 5, 17, 3, _grau(PAPIER))       # Riss durch die 0 der ersten Ware
    maler.end()
    fund = ports.read_port(bild, _leser(), T0)
    assert fund.port.wishes == (Wish("Corn", None, 70000, 80), *(Wish(*w) for w in WARE[1:]))
    assert not fund.complete


def test_a_number_that_leaves_the_field_is_never_read_cut_off() -> None:
    """Von Peters sechs Häfen hatte noch keiner etwas bekommen, breitere Zahlen
    kennt das Programm also nicht."""
    for da in (1234, 23456, 123456, 223456, 1234567, 12345678, 123456789):
        [wunsch] = ports.read_port(_hafen([("Corn", da, 280000, 80)]), _leser(waren=("Corn",)), T0).port.wishes
        assert wunsch.sent in (da, None) and wunsch.wanted in (280000, None) and wunsch.bonus in (80, None)
    assert wunsch == Wish("Corn", None, 280000, None)


def test_a_bonus_comes_in_tens_and_with_its_percent_sign() -> None:
    """Fehlt das Zeichen, kann auch eine Ziffer fehlen."""
    ohne = ports.read_port(_hafen(prozent=False), _leser(), T0)
    assert [w[1:] for w in ohne.port.wishes] == [(da, soll, None) for _w, da, soll, _b in WARE]
    schwarz = ports.read_port(_hafen(bonus_farbe=_grau(20)), _leser(), T0)        # der Bonus ist grün
    assert [w.bonus for w in schwarz.port.wishes] == [None] * 3
    fund = ports.read_port(_hafen([("Corn", 0, 70000, 86)]), _leser(waren=("Corn",)), T0)
    assert fund.port.wishes == (Wish("Corn", 0, 70000, None),) and not fund.complete


# --- Datei --------------------------------------------------------------------- #

def test_each_league_keeps_the_last_reading_of_each_port() -> None:
    alt, neu = Port("Pondium", (Wish("Corn", 0, 70000, 80),), T0), Port("Pondium", (Wish("Corn", 9, 70000, None),), T0)
    anderer = Port("Te Onui", (), T0)
    for liga, port in ((LIGA, alt), (LIGA, anderer), ("Standard", alt), (LIGA, neu)):
        assert ports.put(KONTO, liga, port)
    assert ports.load(KONTO, LIGA) == {"Pondium": neu, "Te Onui": anderer}
    assert ports.load(KONTO, "Standard") == {"Pondium": alt}
    assert ports.load(KONTO, "Hardcore") == ports.load("PeterM#1", LIGA) == {}


def test_an_unreadable_file_is_never_overwritten() -> None:
    pfad = league_file.path("kingsmarch-ports", KONTO)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text('{"Covens": {"Pon', encoding="utf-8")
    assert not ports.put(KONTO, LIGA, Port("Pondium", (), T0))
    assert ports.load(KONTO, LIGA) == {}
    assert pfad.read_text(encoding="utf-8") == '{"Covens": {"Pon'


# --- Was daraus wird ------------------------------------------------------------ #

def _fahrt(ware: str, art: str) -> Voyage:
    return Voyage(T0, LIGA, "Pondium", (ware,), BACK, T0, {art: {f"{art} X": 1}})


def test_the_note_tells_only_what_the_player_found_out() -> None:
    port = Port("Pondium", (Wish("Corn", 0, 1, 80), Wish("Bismuth", 0, 1, 60), Wish("Orgourd", 0, 1, None)), T0)
    wissen = shipping.knowledge([_fahrt("Corn", "Flasks"), _fahrt("Bismuth", "Belts"),
                                 _fahrt("Bismuth", "Belts")._replace(sent=T0.replace(hour=1))])
    assert ports.note(port, wissen).split("<br>") == [
        "<b>Corn</b> +80%: brought Flasks ❔", "<b>Bismuth</b> +60%: brought Belts ✅",
        "<b>Orgourd</b> +?: not sent yet"]
    vieles = _fahrt("Corn", "Flasks")._replace(found={a: {"X": 1} for a in ("Wands", "Belts", "Rings", "Bows")})
    assert "brought Belts, Bows +2 more ❔" in ports.note(port, shipping.knowledge([vieles]))


def test_among_equal_questions_the_one_with_a_bonus_wins() -> None:
    wunsch = (shipping.CROPS[-1], shipping.PORTS[-1])
    assert (shipping.orders([])[0].cargo[0], shipping.orders([])[0].port) != wunsch
    erster = shipping.orders([], boni={wunsch: 60, (shipping.CROPS[1], shipping.PORTS[1]): 20})[0]
    assert (erster.cargo[0], erster.port) == wunsch
    # Was schon unterwegs ist, wird auch mit Bonus nicht noch einmal gefragt.
    fahrt = _fahrt(wunsch[0], "Flasks")._replace(port=wunsch[1], state=AT_SEA, back=None, found={})
    assert all((o.cargo[0], o.port) != wunsch for o in shipping.orders([fahrt], boni={wunsch: 60}))
