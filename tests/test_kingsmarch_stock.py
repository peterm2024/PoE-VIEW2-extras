"""Das Lager lesen und daraus Aufträge mit Mengen machen (§4.98).

Peters Bilder liegen nicht im Repo, die Zahlen zeichnet ``_lager`` aus den
Vorlagen des Ziffernlesers. Was eine Ware bringt, ist hier ERFUNDEN."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage, QPainter

from poe_view.services import text_recognition
from pvx_kingsmarch import paper, ports, shipping, shipping_log, stock
from pvx_kingsmarch import shipping_panel as sp
from pvx_kingsmarch.shared import league_file
from pvx_kingsmarch.window import DustWindow
from pvx_kingsmarch.shipping import (AT_SEA, BACK, CANCELLED, CROPS, GOODS, METALS, MIN_VALUE, PORTS,
                                     ROWS, Order, Stock, Voyage)
from tests.test_kingsmarch_ports import _breit, _schreibe
from tests.test_kingsmarch_recruits import FREI, _bild, _fenster, _grau, panel, welt  # noqa: F401

KONTO, LIGA = "TestAccount#1234", "Covens"
T0 = datetime(2026, 12, 27, 22, 57)
HAFEN = PORTS[0]
A, B, C = CROPS[:3]
M, N = METALS[:2]
ZAHLEN = (0, 12, 0, 5, 0, 379, 1462, 1862, 1303, 370, 0, 85, 0, 0, 300, 31)


def _lager(zahlen=ZAHLEN) -> QImage:
    """Das Papier wird wie im Spiel nach unten dunkler, von 135 auf 70."""
    bild = QImage(2560, 1440, QImage.Format.Format_RGB32)
    bild.fill(_grau(60))
    maler = QPainter(bild)
    for k, zahl in enumerate(zahlen):
        y = round(327 + 35.25 * k)
        maler.fillRect(1081, y - 16, 113, 32, _grau(135 - 4 * k))
        if zahl is not None:
            # ``_schreibe`` setzt einen Tausenderpunkt; hier steht im Spiel keiner,
            # und er stört nicht: Er ist niedriger als eine Ziffer.
            _schreibe(maler, zahl, 1189 - _breit(zahl), y - 6, _grau(20))
    maler.end()
    return bild


def _rest(**mehr: int) -> dict:
    """``Wheat=100``, ``Bismuth_ore=5``."""
    rest = dict.fromkeys(ROWS, 0)
    for name, zahl in mehr.items():
        gut, _, form = name.partition("_")
        rest[next(z for z in ROWS if z.good.replace(" ", "") == gut and z.form == form)] = zahl
    return rest


def _fahrt(ware: str, art: str = "", hafen: str = HAFEN, **mehr) -> Voyage:
    f = Voyage(T0 - timedelta(days=1), LIGA, hafen, (ware,), BACK, T0, {art: {f"{art} X": 1}} if art else {})
    return f._replace(**mehr)


def _wert(auftrag: Order) -> int:
    return sum(z.value * n for z, n in auftrag.load)


# --- Lesen -------------------------------------------------------------------- #

@pytest.mark.parametrize("hoehe", (1200, 1440, 2160))
def test_every_row_is_read_even_where_the_paper_is_dark(hoehe) -> None:
    fund = stock.read_stock(_lager() if hoehe == 1440 else _lager().scaledToHeight(
        hoehe, Qt.TransformationMode.SmoothTransformation), T0)
    assert fund.stock == Stock(T0, ZAHLEN[:15], 31) and fund.complete
    f = hoehe / 1440
    assert fund.box == QRect(*(round(v * f) for v in (690, 190, 540, 760)))


def test_something_taller_than_the_digits_is_no_one() -> None:
    def balken(breit: int, hoch: int):
        return [(x + 1, y) for x in range(breit) for y in range(hoch)]

    assert paper.number([balken(5, 30)]) == "1"
    assert paper.number([balken(10, 60)]) is None


def test_other_windows_are_no_stock() -> None:
    leer = QImage(2560, 1440, QImage.Format.Format_RGB32)
    leer.fill(_grau(150))
    for bild in (leer, _fenster("", FREI, hafen=True), _fenster("Shipping", FREI),
                 _lager([None] * 5 + list(ZAHLEN[5:]))):
        assert stock.read_stock(bild) is None


def test_an_unreadable_row_stays_open_and_is_not_taken_for_nothing() -> None:
    bild = _lager()
    maler = QPainter(bild)
    maler.fillRect(1100, 327 + 6 * 35 + 1, 90, 4, _grau(111))       # Riss durch 1462
    maler.end()
    fund = stock.read_stock(bild, T0)
    assert fund.stock.counts == (*ZAHLEN[:6], None, *ZAHLEN[7:15]) and not fund.complete


def test_the_stock_is_kept_per_league() -> None:
    stand = Stock(T0, (*ZAHLEN[:14], None), None)
    assert stock.load(KONTO, LIGA) is None
    assert stock.put(KONTO, LIGA, stand) and stock.put(KONTO, "Standard", stand._replace(dust=4))
    assert stock.load(KONTO, LIGA) == stand and stock.load(KONTO, "Standard").dust == 4
    pfad = league_file.path("kingsmarch-stock", KONTO)
    pfad.write_text("{kaputt", encoding="utf-8")
    assert stock.load(KONTO, LIGA) is None and not stock.put(KONTO, LIGA, stand)
    assert pfad.read_text(encoding="utf-8") == "{kaputt"


# --- Aufträge ------------------------------------------------------------------- #

def test_the_values_are_those_the_game_shows() -> None:
    """379 Crimson-Barren zeigte das Spiel als 6.064."""
    assert 379 * ROWS[5].value == 6064 and [z.form for z in ROWS] == ["ore"] * 5 + ["bars"] * 5 + [""] * 5


def test_without_a_stock_the_orders_name_no_amounts() -> None:
    assert all(not o.load and not o.missing for o in shipping.orders([]))
    assert shipping.available(None, [], LIGA) is None


def test_what_can_be_loaded_goes_first_and_no_bar_is_promised_twice() -> None:
    rest = _rest(Bismuth_bars=1303, Wheat=9000)
    for runde in range(20):
        auftraege = shipping.orders([], runde, lager=rest)
        assert [o.missing for o in auftraege] == [0, 0, 0]
        assert {w for o in auftraege for w in o.cargo} == {"Bismuth", "Wheat"}
        assert all(MIN_VALUE <= _wert(o) < MIN_VALUE + 60 for o in auftraege)
        for zeile, da in rest.items():
            assert sum(n for o in auftraege for z, n in o.load if z == zeile) <= da
    assert rest == _rest(Bismuth_bars=1303, Wheat=9000)             # nicht verändert


def test_bars_are_loaded_before_ore() -> None:
    auftrag = next(o for o in shipping.orders([], lager=_rest(Bismuth_bars=900, Bismuth_ore=5000)) if not o.missing)
    assert [(z.form, n) for z, n in auftrag.load] == [("bars", 900), ("ore", 417)]


def test_a_known_good_fills_the_ship_before_an_unknown_one() -> None:
    rest = _rest(Wheat=2000, Corn=2000, Pumpkin=2700)           # 24.000, 30.000, 48.600
    wissen = shipping.knowledge([_fahrt(B, "Flasks")])
    stufe, auftrag = shipping._aus_dem_lager(wissen, set(), rest, shipping.UNKNOWN, A, HAFEN)
    assert (stufe, auftrag.cargo) == (0, (A, B)) and "Corn fills it up" in auftrag.reason
    # Umgekehrt klärt die Bekannte ihre zweite Fahrt, und Neues gehört der anderen.
    stufe, auftrag = shipping._aus_dem_lager(wissen, set(), _rest(Wheat=2200, Corn=2000),
                                             shipping.SUSPECTED, B, HAFEN)
    assert (stufe, auftrag.cargo) == (0, (B, A)) and "What is new belongs to it" in auftrag.reason
    # Ist nichts bekannt, fahren zwei Unbekannte.
    erster = shipping.orders([], lager=_rest(Wheat=2200, Corn=2000))[0]
    assert set(erster.cargo) == {A, B} and "a later voyage will tell" in erster.reason
    assert _wert(erster) >= MIN_VALUE and not erster.missing
    # Reicht eine allein, geht sie vor.
    assert {shipping.orders([], r, lager=_rest(Wheat=2200, Corn=2000, Pumpkin=3000))[0].cargo
            for r in range(20)} == {(C,)}


def test_too_little_of_everything_says_how_much_is_missing() -> None:
    erster = shipping.orders([], lager=_rest(Wheat=2000, Corn=100))[0]
    assert (erster.cargo, erster.missing, erster.load[0][1]) == ((A,), 26_000, 2000)
    leer = shipping.orders([], lager=_rest())
    assert len(leer) == 3 and all(o.missing == MIN_VALUE and not o.load for o in leer)


def test_a_pinch_of_a_good_is_no_question() -> None:
    """Mit ein paar Stück an Bord sagt eine Fahrt über die Ware nichts."""
    rest = _rest(Wheat=9000, Corn=600)                              # Corn: 9.000
    stufe, auftrag = shipping._aus_dem_lager(shipping.knowledge([]), set(), rest, shipping.UNKNOWN, B, HAFEN)
    assert (stufe, auftrag.cargo, auftrag.missing) == (2, (B,), 41_000)


def test_orders_stay_while_they_can_be_loaded() -> None:
    rest = _rest(Bismuth_bars=1000, Wheat=4200, Verisium_bars=600)
    erst = shipping.orders([], lager=rest)
    assert not any(o.missing for o in erst)
    fahrt = _fahrt(erst[0].cargo[0], hafen=erst[0].port, state=AT_SEA)
    weniger = {z: 0 if z.good in erst[0].cargo else n for z, n in rest.items()}
    danach = shipping.orders([fahrt], stehen=erst[1:], lager=weniger)
    assert [(o.port, o.cargo) for o in danach[:2]] == [(o.port, o.cargo) for o in erst[1:]]
    # Was nicht mehr da ist, weicht einem, der geht.
    neu = shipping.orders([], stehen=erst, lager=_rest(Pumpkin=9000))
    assert neu[0].cargo == (C,) and not neu[0].missing


def test_what_a_ship_took_counts_again_only_after_the_next_reading() -> None:
    stand = Stock(T0, ZAHLEN[:15])
    danach = _fahrt("Bismuth", sent=T0 + timedelta(minutes=1), state=AT_SEA, back=None)
    rest = shipping.available(stand, [danach], LIGA)
    assert shipping.worth(rest, "Bismuth") == 0 and shipping.worth(rest, "Verisium") == 370 * 90
    for f in (danach._replace(state=CANCELLED), danach._replace(league="Standard"), _fahrt("Bismuth")):
        assert shipping.worth(shipping.available(stand, [f], LIGA), "Bismuth") == 1303 * 50 + 5 * 12
    assert shipping.available(stand._replace(counts=(None,) * 15), [], LIGA) == _rest()


# --- Fenster und Taste ------------------------------------------------------------ #

@pytest.fixture
def reiter(qapp):
    p = sp.ShippingPanel(lambda: LIGA, lambda: KONTO)
    yield p
    p.deleteLater()


def _texte(widget) -> str:
    return " ".join(k.text() for k in widget.findChildren(sp.QLabel) if not k.isHidden())


def test_the_tab_names_amounts_and_asks_for_a_new_reading(reiter) -> None:
    assert "press the key" in reiter.rule.text() and "📦" not in _texte(reiter.tiles)
    assert "press the key once more" in reiter.order_note(1)
    jetzt = datetime.now() - timedelta(minutes=5)
    stock.put(KONTO, LIGA, Stock(jetzt, (0,) * 8 + (1303,) + (0,) * 5 + (None,), 0))
    reiter.refresh()
    assert "📦 65,150" in _texte(reiter.tiles)
    erster = reiter.orders[0]
    assert "📦 Load <b>1,000 Bismuth bars</b>" in _texte(reiter)
    erste = f"⚓ <b>{erster.port}</b>: 1,000 Bismuth bars"
    assert reiter.order_note() == f"{erste}<br>Stock read {jetzt:%H:%M}"
    # Zwei Schiffe liegen im Hafen, die Ware reicht für eins.
    assert reiter.order_note(2) == (f"{erste}<br>No other order fits: 15,150 of 50,000 left<br>"
                                    f"Stock read {jetzt:%H:%M}")
    assert "Not enough yet: 15,150 of 50,000" in _texte(reiter)          # was der zweite noch bekäme
    unterwegs = Voyage(jetzt + timedelta(seconds=9), LIGA, HAFEN, ("Bismuth",), load=(("Bismuth", "bars", 300),))
    shipping_log.put(KONTO, LIGA, unterwegs)
    reiter.refresh()
    assert "📦 50,150" in _texte(reiter.tiles)          # ohne das inzwischen Verschiffte
    shipping_log.put(KONTO, LIGA, unterwegs._replace(state=CANCELLED))
    reiter.refresh()
    reiter.send(erster.port, erster.cargo)
    assert "Read your stock again" in reiter.rule.text() and "Bismuth" in reiter.rule.text()
    assert reiter.order_note().startswith("No order fits: ") and "press again" in reiter.order_note()
    assert "📦 0" in _texte(reiter.tiles)               # die Kachel zählt das Verschiffte nicht mehr


def test_the_key_reads_the_stock_and_notes_the_orders_beside_it(panel, welt) -> None:  # noqa: F811
    panel._order_note = lambda frei: "⚓ hin damit"
    welt["bild"] = _lager()
    panel.read_now()
    assert panel.status.text() == "Stock read: 9 goods"
    assert stock.load("", LIGA).counts == ZAHLEN[:15]
    [schild] = panel.overlay.labels
    assert schild.text() == "⚓ hin damit"
    assert not text_recognition.unread_dir().exists()


def test_port_and_stock_are_read_with_one_press(panel, welt) -> None:  # noqa: F811
    """Auf Peters Bild vom 2026-12-21 steht beides offen."""
    panel._order_note = lambda frei: "⚓ hin damit"
    port = ports.Port("Kalguur", (ports.Wish("Corn", 0, 70000, 80),), T0)
    welt["hafen"] = ports.Found(port, True, QRect(1455, 775, 465, 372), QRect(1455, 1151, 465, 92))
    welt["bild"] = _lager((*ZAHLEN[:14], None, 31))
    panel.read_now()
    assert panel.status.text() == ("Kalguur: 1 favoured resources read. "
                                   "Stock read: 8 goods, 1 could not be read")
    assert len(panel.overlay.labels) == 2
    assert stock.load("", LIGA) is not None and ports.load("", LIGA) == {"Kalguur": port}
    [bild] = text_recognition.unread_dir().glob("stock-*.png")
    assert QImage(str(bild)).width() == 540


def test_the_note_names_the_orders_made_from_the_new_reading(welt) -> None:  # noqa: F811
    """Durch das ganze Fenster: gelesen, Aufträge neu, dann erst das Schild."""
    fenster = DustWindow(lambda _l: [], lambda _l: None, lambda: LIGA, account=lambda: KONTO,
                         area=lambda: welt["area"])
    welt["bild"] = _lager()
    fenster.recruits._grab = lambda: welt["bild"]
    fenster.recruits.read_now()
    [schild] = fenster.recruits.overlay.labels
    assert "1,667 Petrified Amber bars" in schild.text() and "1,000 Bismuth bars" in schild.text()
    assert schild.text() == fenster.shipping.order_note()
    fenster.close()
    fenster.deleteLater()
