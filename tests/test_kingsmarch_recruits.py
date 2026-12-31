"""Raulfs Arbeiterliste lesen und bewerten (§4.84).

Peters Bildschirmfotos liegen nicht im Repo. Die Bilder hier zeichnet
``_bild`` aus denselben Vorlagen, mit denen verglichen wird: Geprüft wird
der Weg vom Bild zum Ergebnis, nicht, ob die Vorlagen dem Spiel gleichen
(das tut ``tools/make_worker_patterns.py`` an den echten Bildern).
"""

from __future__ import annotations

import base64
import zlib
from datetime import datetime

import pytest
from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

from poe_view import config, extras
import pvx_kingsmarch as kingsmarch
from pvx_kingsmarch import look
from pvx_kingsmarch import output as out
from pvx_kingsmarch import ports
from pvx_kingsmarch import recruit_log as rl
from pvx_kingsmarch import recruit_panel as rp
from pvx_kingsmarch import recruits as r
from pvx_kingsmarch import workers as w
from pvx_kingsmarch.recruits import Recruit, Skill
from pvx_kingsmarch.worker_patterns import (JOB_PATTERNS, ORE_NAME_PATTERNS,
                                                         ORE_TITLE_PATTERNS, RANK_PATTERNS,
                                                         STATION_PATTERNS)
from poe_view.extras import api
from poe_view.services import digits, text_recognition
from poe_view.ui import game_capture as gc
from poe_view.ui.theme import DASH_OK

PAPIER, TINTE = 150, 20
LINKS = 605


def _muster(ziffer: str):
    """13 Zeilen hoch, die 1 wie im Spiel niedriger."""
    hoch = 12 if ziffer == "1" else 13
    return next(m for m in digits.PATTERNS[ziffer] if len(m[1]) == hoch)


def _ziffer(maler, ziffer: str, x: int, y: int) -> int:
    breite, zeilen = _muster(ziffer)
    for j, bits in enumerate(zeilen):
        for i in range(breite):
            if bits >> (breite - 1 - i) & 1:
                maler.fillRect(x + i, y + j, 1, 1, _grau(TINTE))
    return x + breite


def _grau(wert: int) -> QColor:
    return QColor(wert, wert, wert)


def _zahl(maler, zahl: int, rechts: int, y: int) -> None:
    """Rechtsbündig, mit einem Punkt vor den letzten drei Ziffern."""
    text = str(zahl)
    x = rechts - sum(_muster(z)[0] + 1 for z in text) - (3 if len(text) > 3 else 0)
    for i, z in enumerate(text):
        x = _ziffer(maler, z, x, y) + 1
        if len(text) - i == 4:
            maler.fillRect(x, y + 11, 2, 2, _grau(TINTE))
            x += 3


def _strich(maler, x: int, y: int, buchstabe: bool = True) -> None:
    """Der Schrägstrich, dahinter das "h" von "/h"."""
    for j in range(20):
        maler.fillRect(x + round(5 * (19 - j) / 19), y + j, 2, 1, _grau(TINTE))
    if buchstabe:
        maler.fillRect(x + 9, y + 1, 2, 15, _grau(TINTE))
        maler.fillRect(x + 11, y + 6, 4, 2, _grau(TINTE))
        maler.fillRect(x + 15, y + 6, 2, 10, _grau(TINTE))


def _bild(zeilen, links: int = LINKS, breite: int = 2560, eigene=()) -> QImage:
    """``zeilen``: Raulfs Angebot, ``eigene``: (Berufe, Lohn) der rechten Liste."""
    bild = QImage(breite, 1440, QImage.Format.Format_RGB32)
    bild.fill(_grau(30))
    maler = QPainter(bild)
    maler.fillRect(links - 20, 250, 640, 840, _grau(PAPIER))
    if eigene:
        maler.fillRect(links + 736, 250, 640, 840, _grau(PAPIER))
    alle = [(links, 0, i, *z) for i, z in enumerate(zeilen)]
    alle += [(links + 756, 40, i, skills, None, lohn) for i, (skills, lohn) in enumerate(eigene)]
    for rand, strich_ab, nummer, skills, kosten, lohn in alle:
        y = r._oben(nummer)
        maler.fillRect(rand + 423, y + strich_ab, 1, 80 - strich_ab, _grau(70))
        for i, (job, rang) in enumerate(skills):
            _symbol(maler, rand + 16 + round(i * 37.3), y, job, rang)
        if kosten is not None:
            _zahl(maler, kosten, rand + 545, y + 13)
        _zahl(maler, lohn, rand + 530, y + 52)
        _strich(maler, rand + 533, y + 49)
    maler.end()
    return bild


def _symbol(maler, x: int, y: int, job: str, rang: int, muster=None) -> None:
    """Rang V bekommt den Ring und absichtlich die Zahl von IV: So las sich
    am Schiff der Rumpf neben dem "V"."""
    if rang == 5:
        maler.setPen(QPen(QColor(230, 170, 40), 5))
        maler.drawEllipse(QPointF(x + 19.3, y + 60), 15.5, 15.5)
    felder = [(i, j) for j in range(12) for i in range(12) if not (i >= 7 and j >= 6)]
    for (i, j), wert in zip(felder, muster or JOB_PATTERNS[job]):
        for k in range(int(wert)):                              # so viele der neun Pixel
            maler.fillRect(x + 1 + 3 * i + k % 3, y + 42 + 3 * j + k // 3, 1, 1, _grau(TINTE))
    for k, wert in enumerate(RANK_PATTERNS[min(rang, 4)]):
        maler.fillRect(x + 22 + k % 13, y + 64 + k // 13, 1, 1, _grau(wert))


ZEILEN = [
    ((("Mining", 5), ("Smelting", 3)), 3842, 840),
    ((("Mapping", 2), ("Disenchanting", 1)), 2490, 1310),
    ((("Shipping", 4), ("Farming", 2), ("Mining", 1)), 504, 73),
]


EIGENE = [
    ((("Shipping", 5), ("Smelting", 4), ("Mining", 4)), 957),
    ((("Farming", 1),), 117),
]


def _als_recruits(zeilen) -> tuple[Recruit, ...]:
    return tuple(Recruit(i, tuple(Skill(*s) for s in skills), kosten, lohn)
                 for i, (skills, kosten, lohn) in enumerate(zeilen))


def test_every_job_rank_and_number_is_read() -> None:
    blatt = r.read_recruits(_bild(ZEILEN))
    assert blatt.recruits == _als_recruits(ZEILEN)
    assert blatt.row_rect(blatt.recruits[1]).topLeft().toTuple() == (LINKS, 487)


@pytest.mark.parametrize("zeilen", [ZEILEN, []])
def test_the_own_workers_beside_it_are_read_too(zeilen) -> None:
    """Auch, wenn Raulf niemanden mehr anbietet."""
    blatt = r.read_recruits(_bild(zeilen, eigene=EIGENE))
    eigene = tuple(Recruit(i, tuple(Skill(*s) for s in skills), None, lohn, own=True)
                   for i, (skills, lohn) in enumerate(EIGENE))
    assert blatt.recruits == _als_recruits(zeilen) + eigene
    assert blatt.row_rect(eigene[1]).topLeft().toTuple() == (LINKS + 756, 487)


def _klein(bild: QImage) -> QImage:
    """Wie bei weniger Bildpunkten: blasser, und Nachbarn berühren sich. Die Muster
    haben Striche von einem Pixel, dünner als das Spiel; in 1080 Zeilen zerfallen sie."""
    return bild.scaledToHeight(1200, Qt.TransformationMode.SmoothTransformation)


def test_a_smaller_picture_reads_the_same() -> None:
    """Peter, 2026-12-31: "mit Delve und Kingsmarch bei 1080p anfangen"."""
    blatt = r.read_recruits(_klein(_bild(ZEILEN, eigene=EIGENE)))
    assert blatt.recruits[:3] == _als_recruits(ZEILEN)
    assert [w.wage for w in blatt.recruits[3:]] == [957, 117]
    fenster = w.read_workers(_klein(_fenster("Smelting", FREI, HIER, vorrat=VORRAT, erz=4)))
    assert fenster.recruits == _eigene(FREI, False) + _eigene(HIER, True)
    assert (fenster.job, fenster.amounts) == ("Smelting", tuple(VORRAT))
    assert fenster.ores == w.read_workers(_fenster("Smelting", FREI, HIER, vorrat=VORRAT, erz=4)).ores


@pytest.mark.parametrize("enger", [0, 1, 2])
@pytest.mark.parametrize("ziffer", "0123456789")
def test_a_digit_stuck_to_the_slash_never_becomes_another(ziffer, enger) -> None:
    bild = QImage(66, 28, QImage.Format.Format_RGB32)
    bild.fill(_grau(PAPIER))
    maler, x = QPainter(bild), 6
    for z in f"5{ziffer}":
        x = _ziffer(maler, z, x, 6) + 1
    _strich(maler, x - enger, 3)
    maler.end()
    gelesen = r._zahl(r._Grau(bild), 0, 0, 66, 28, True)
    assert gelesen == int(f"5{ziffer}") or enger and gelesen is None


def test_a_missing_digit_spoils_wage_and_price() -> None:
    bild = _bild([((("Mining", 1),), 347, 581), ((("Mining", 1),), 3470, 102)])
    maler = QPainter(bild)
    acht = LINKS + 530 - _muster("1")[0] - 1 - _muster("8")[0] - 1
    maler.fillRect(acht, r._oben(0) + 50, _muster("8")[0], 20, _grau(PAPIER))        # die 8 von 581
    maler.fillRect(LINKS + 527, r._oben(1) + 8, 20, 22, _grau(PAPIER))      # die letzten von 3.470
    maler.end()
    assert [(w.wage, w.cost) for w in r.read_recruits(bild).recruits] == [(None, 347), (102, None)]


def test_the_ranks_keep_their_distance_in_a_smaller_picture(monkeypatch) -> None:
    """Mit den scharfen Vorlagen lag III dort nur knapp vor II (an Peters Bildern 0,02)."""
    g = r.grey(_klein(_bild([((("Mining", 3),), 347, 581)])))

    def vorsprung() -> float:
        (a, rang), (b, _zweiter), *_rest = r.rank_scores(g, LINKS + 16, r._oben(0), 3)
        assert rang == 3
        return a - b
    weich = vorsprung()
    g.soft = False
    assert weich > vorsprung() + 0.02


def test_a_single_one_is_no_price() -> None:
    """Auf einem fremden Fenster wurde eine Zierlinie zu Kosten von 1."""
    assert r.read_recruits(_bild([((("Mining", 1),), 1, 102)])).recruits[0].cost is None


def test_the_list_is_found_wherever_the_window_stands() -> None:
    assert r.read_recruits(_bild(ZEILEN, links=162)).left == 162


def test_another_window_height_only_changes_the_place() -> None:
    bild = _bild(ZEILEN).scaledToHeight(2880, Qt.TransformationMode.FastTransformation)
    blatt = r.read_recruits(bild)
    assert blatt.scale == 2 and blatt.recruits == _als_recruits(ZEILEN)
    assert blatt.row_rect(blatt.recruits[0]) == QRect(2 * LINKS, 780, 1166, 166)


def test_without_the_window_there_is_nothing() -> None:
    leer = QImage(2560, 1440, QImage.Format.Format_RGB32)
    leer.fill(_grau(PAPIER))
    assert r.read_recruits(leer) is None
    maler = QPainter(leer)
    maler.fillRect(900, 300, 1, 300, _grau(60))         # irgendein Strich
    maler.end()
    assert r.read_recruits(leer) is None


def test_a_damaged_digit_gives_no_number_instead_of_a_shorter_one() -> None:
    """Beim Bau wurde aus 3.842, dessen letzte Ziffern zusammenhingen, eine 3."""
    bild = _bild([((("Mining", 1),), 3842, 1310)])
    maler = QPainter(bild)
    maler.fillRect(LINKS + 525, r._oben(0) + 18, 20, 2, _grau(TINTE))       # verbindet 4 und 2
    maler.fillRect(LINKS + 533, r._oben(0) + 45, 8, 30, _grau(PAPIER))      # kein "/"
    maler.end()
    gelesen = r.read_recruits(bild).recruits[0]
    assert gelesen == Recruit(0, (Skill("Mining", 1),), None, None) and not gelesen.complete


def test_a_digit_touching_the_slash_or_a_pale_one_spoils_the_wage() -> None:
    """Umgerechnet auf 1200 Zeilen wurde aus 581 eine 58, auf 1080 aus 319 eine 119."""
    bild = _bild([((("Mining", 1),), 347, 581), ((("Mining", 1),), 347, 310)])
    maler = QPainter(bild)
    maler.fillRect(LINKS + 526, r._oben(0) + 58, 8, 2, _grau(TINTE))        # 1 hängt am "/"
    maler.end()
    y = r._oben(1)
    for x in range(LINKS + 485, LINKS + 514):               # die 3 nur noch blass
        for yy in range(y + 50, y + 68):
            if bild.pixelColor(x, yy) == _grau(TINTE) and x < _erste_luecke(bild, y + 52):
                bild.setPixelColor(x, yy, _grau(85))
    assert [w.wage for w in r.read_recruits(bild).recruits] == [None, None]


# Peters Bild vom 2026-12-29, nur das Feld "3.807/h" in Graustufen (66 x 28).
_LOHN_3807 = (
    'c-l2o`&-%u6#XaeZ_MudX6I_FZP#wLQ`%{3yGoU!f}*@aLU@HF5+Dx}!YdGh-T%CEV|TxZ;+J#ox#vEjC|ZSKxZnta#b'
    'O!E=d(FtGWJKF?@z|#@pLj7d#>XS5suYI7~Q)&T~#%;)9FOf_xsgyu?)jtHk}2`5(Kl^bmDuiHyZgM7=vKsxkKBrZQHV'
    'Xy`BL)9=*-6T1TrWT1KlCXJ0@~FrQ74)gQTDj34{{$oIUF8!IqPquYgoI24X$7zAOs1kVZ&7ZKwb7z+R#;kmBou>`Z<2'
    'fW)g3_OOe>uM)905yc+YQ0`Vz?_XhOvXP1_&z9^#6bz>V9-YygFb)uSd9iGvak6UJPlyOav7UCjq$M!;A0X{fP-0n@bt'
    'JEo#FTY-bd`lDg=DV4A2oXz{JUP3j8#-)*U*|(6WvX3#<W#pbQ-Z-@k((VjEab$P`=&%3$<7HU`yrzBhD+L!o57q4)pS'
    'plezT4}&!$L)MRWg!x^f<U<?5GJBvK$KAB)u%DrKv6o##*VOj?dJO?#*h-~R$_n)d%SDUM=d-N?pvSf2;}oipFZ20)E;'
    'n@SJe@Fu5l2^3l{Vv}=)V1E|MvOMwFQPT2>u}m|NJ}BrZ@gRphxwIyg`VcAR$d9Fnr=Fj2<*7ttjGAShZg-S7kb84MA{'
    '9$?5b>+V}I6_x&`zgbVrn^={I#?4!pf7}B2-l*po$no<u}C}Fu^|4MWgPsd`uL&>j6%;BF;F%9FFRCPzbU!)Qmxx3dh&'
    'gj+avm@G4VM8-Je*kgvop-Yt<|zo~(`U3*@?DocqJ!=i$_+iw+ka(RW<T-iPD{~yMb)?HPE|YA%w#fS;i!M>*|#6vpQK'
    ';z(?((F&<E^-n*)R6R49W<x}|eXO;JiwI!_5Bt(0#78qd%z!~q@pybhy_$3yp&Hk=_HVF2t4x`c&?o4nSa6Uh6OKH_tm'
    'uvV=?k{540eHdZd;4N~!KRyiI;SrrU^c=e|_yPlLD{*4<`n|U=a1y@KL8qf^Q>)o*Tp#kNdj6D8!RS}wvR(JZM`+K|+2'
    'A>qOw-)kwM^?IVRgH`-qxYU4EsvEy-m$VU6%5|IF9R~PmWF7ww+A5?q81`$JyQ-^iS!PX`a!wX<APX;=@2^nyQ}C+eW?'
    'dgc`CeiB(9jEtA*Pd`st+O|Kot-c9T#b_#>O@tJ<v+00-SGj!YQ-RWt<MbJ*^jU-9Gkt9lzP{F<qdWMn9yx-i-_4)&rJ'
    's1=+1tVTwJ)Pz0GoHQRo1`V5s(cz-l}e?IpGs8{D|nrkEc@>0(%|D~81dT1iwnUj?=P5={5SmHgL}=UTr8K0#bT)>h(e'
    'jKO;^_#jZIY_FdF~WQTUFwnk|LDb`%9r`cSV)wHo9Lm5Lyg@f4uYxYN`-JqAKxs{<Ckpq+<wa=oE+I_*}gS(7Bn$Wo~S'
    '`^0Kh6sxGCn8)Ss>U{W>7|EzsTjAX36#^M+^+vPNXvm@{?a5;0=B5;TfIulX*O*K$m;sGu3;mI6H5u>MYc)~A7vvGDqJ'
    ';cnSpbJvy1FS8Zy)07DwoY6Ya5D{cC#)cC90J1cCB8++ma}Xf*?S1U8o5BrBbcsZwrOn{MFUXEsoAr_TmyKF1Oi`B^Df'
    'mN)@&VbyfudT`Lz0<zf;4sgw{mxD?ly7nj*wE_ZpJ`S$HU1pE44')


def test_a_pale_thin_digit_among_strong_ones_is_read() -> None:
    """Peter: "The Wage could not be read". Bei festen Schwellen war die 3 der
    strengen zu dünn und die 0 der weichen zu dick."""
    roh = zlib.decompress(base64.b85decode(_LOHN_3807))
    g = r._Grau(QImage(roh, 66, 28, 66, QImage.Format.Format_Grayscale8).copy())
    assert r._zahl(g, 0, 0, 66, 28, True) == 3807


def _erste_luecke(bild: QImage, y: int) -> int:
    """Rechts neben der ersten Ziffer des Lohns."""
    spalten = [any(bild.pixelColor(x, yy).red() < 100 for yy in range(y, y + 13))
               for x in range(LINKS + 485, LINKS + 530)]
    return LINKS + 485 + spalten.index(False, spalten.index(True))


def test_an_unknown_symbol_is_a_question_mark_not_a_guess() -> None:
    bild = _bild([((("Mining", 1),), 347, 102)])
    maler = QPainter(bild)
    maler.fillRect(LINKS + 17, r._oben(0) + 42, 36, 36, _grau(TINTE))
    maler.end()
    assert r.read_recruits(bild).recruits[0].skills == (Skill("", None),)


def test_a_glow_around_the_symbol_does_not_hide_the_job() -> None:
    """Peter, 2026-12-27: "could not be read completely" stand an jedem Schiff
    und jeder Schaufel mit Rang IV und an der Spitzhacke mit Rang V."""
    bild = _bild([((("Farming", 4),), 1730, 319)])
    maler = QPainter(bild)
    maler.fillRect(LINKS + 17, r._oben(0) + 42, 21, 2, _grau(TINTE))        # Stück vom Ring
    maler.end()
    g = r._Grau(bild)
    abstand = r.job_distances(g, LINKS + 16, r._oben(0))[0][0]
    assert 0.12 < abstand < 0.2                         # so viel wie auf den echten Bildern
    assert r.read_recruits(bild).recruits[0].skills == (Skill("Farming", 4),)


def test_a_pickaxe_that_looks_a_bit_like_a_hammer_is_still_read() -> None:
    """Gobalts Spitzhacke lag 0,0497 vor dem Hammer, verlangt waren 0,05
    (Peters Bild, 2026-12-27)."""
    spitzhacke, hammer = JOB_PATTERNS["Mining"], JOB_PATTERNS["Smelting"]

    def gelesen(felder: int) -> tuple[float, str, str]:
        """Eine Spitzhacke, deren erste Felder die des Hammers sind."""
        bild = QImage(200, 200, QImage.Format.Format_RGB32)
        bild.fill(_grau(PAPIER))
        maler = QPainter(bild)
        _symbol(maler, 50, 50, "", 4, hammer[:felder] + spitzhacke[felder:])
        maler.end()
        g = r._Grau(bild)
        (erster, job), (zweiter, _job2), *_rest = r.job_distances(g, 50, 50)
        return zweiter - erster, job, r.skill_at(g, 50, 50).job

    alle = [gelesen(felder) for felder in range(len(hammer) + 1)]
    knapp = [(job, urteil) for abstand, job, urteil in alle if 0.024 <= abstand < 0.05]
    assert knapp and all(job == urteil for job, urteil in knapp)
    # Fast genau dazwischen bleibt es offen.
    offen = [urteil for abstand, _job, urteil in alle if abstand < 0.02]
    assert offen and set(offen) == {""}


# --- Das Workers-Fenster einer Station ---------------------------------------- #

FREI = [
    ((("Shipping", 5), ("Smelting", 4), ("Mining", 4)), 957),
    ((("Smelting", 3), ("Farming", 2), ("Shipping", 1), ("Mining", 1)), 592),
    ((("Mining", 5), ("Shipping", 3)), 366),
    ((("Farming", 4),), 319),
]
HIER = [((("Smelting", 4), ("Shipping", 2), ("Mining", 2)), 840),
        ((("Smelting", 3), ("Farming", 1)), 581)]


def _raster(maler, muster: str, spalten: int, x: int, y: int, farbe: int = TINTE) -> None:
    for k, wert in enumerate(muster):
        for n in range(int(wert)):
            maler.fillRect(x + k % spalten * 3 + n % 3, y + k // spalten * 3 + n // 3, 1, 1,
                           _grau(farbe))


def _fenster(titel: str, frei=(), hier=(), versatz: int = 0, vorrat=(), erz: int | None = None,
             namen=(), hafen: bool = False) -> QImage:
    """``titel``: Beruf der Station; was es nicht gibt, wird ein fremdes Wort.
    ``erz``: das im Titel. ``vorrat``: je Erz die Menge, am linken Rand der
    Karte; mit ``namen`` (das Auswahlfeld je Karte) in der Stadt, wo hinter dem
    Fenster nur die erste Ziffer hervorschaut. ``hafen``: die Liste im Harbour."""
    bild = QImage(2560, 1440, QImage.Format.Format_RGB32)
    bild.fill(_grau(30))
    maler = QPainter(bild)
    dx, dy = (-584, -42) if hafen else (0, 0)
    maler.fillRect(*((700, 200, 410, 730) if hafen else (860, 230, 840, 940)), _grau(PAPIER))
    muster = STATION_PATTERNS.get(titel) or STATION_PATTERNS["Disenchanting"][::-1]
    if not hafen:
        _raster(maler, muster, len(muster) // 9, 1000, 247)
    if erz is not None:
        _raster(maler, ORE_TITLE_PATTERNS[erz], 14, 1000 + {"Smelting": 67, "Mining": 54}[titel], 247)
    if vorrat and namen:
        maler.fillRect(740, 620, 112, 270, _grau(PAPIER))
        for i, menge in enumerate(vorrat):
            _ziffer(maler, str(menge)[0], 833, 641 + 53 * i)
    elif vorrat:
        maler.fillRect(90, 620, 290, 180, _grau(PAPIER))
        for i, menge in enumerate(vorrat):
            for rechts, zahl in ((160, menge if titel == "Smelting" else 0),
                                 (280, menge if titel == "Mining" else 0)):
                _zahl(maler, zahl, rechts, (639, 673, 707, 741, 774)[i] - 6)
    for zeile, name in enumerate(namen):
        y = 349 + round(zeile * 136.75)
        maler.fillRect(901, y + 43, 272, 36, _grau(5))
        _raster(maler, ORE_NAME_PATTERNS[name] if name in ORE_NAME_PATTERNS
                else ORE_NAME_PATTERNS[0][::-1], 14, 946, y + 48, 230)
    for strich, mitte, karten in ((1470, 63.0, frei), (1054, 62.3, hier)):
        strich += dx
        for zeile, (skills, lohn) in enumerate(karten):
            y = 349 + dy + round(zeile * 136.75)
            maler.fillRect(strich, y + 2, 1, 38, _grau(70))
            for i, (job, rang) in enumerate(skills):
                x = strich + mitte + (i - (len(skills) - 1) / 2) * 37.3
                _symbol(maler, round(x) + versatz, y - 40, job, rang)
            _zahl(maler, lohn, strich - 59, y + 96)
            _strich(maler, strich - 56, y + 93)
    maler.end()
    return bild


def _eigene(karten, assigned: bool) -> tuple[Recruit, ...]:
    return tuple(Recruit(i, tuple(Skill(*s) for s in skills), None, lohn, True, assigned)
                 for i, (skills, lohn) in enumerate(karten))


@pytest.mark.parametrize("job", STATION_PATTERNS)
def test_the_workers_of_a_station_are_read(job) -> None:
    fenster = w.read_workers(_fenster(job, FREI, HIER))
    assert fenster.job == job
    assert fenster.recruits == _eigene(FREI, False) + _eigene(HIER, True)


@pytest.mark.parametrize("versatz", [-2, 2])
def test_a_symbol_two_pixels_beside_its_place_is_still_read(versatz) -> None:
    """Peter, 2026-12-27: Zwei an der Schmelze waren grau umrandet, ihr Rang
    III blieb ungelesen. Die Symbole sitzen nicht alle genau am Platz, und
    aus einem verschobenen III wurde sonst eine II."""
    fenster = w.read_workers(_fenster("Smelting", FREI, HIER, versatz))
    assert fenster.recruits == _eigene(FREI, False) + _eigene(HIER, True)


VORRAT = (378, 1462, 1862, 492, 0)              # Peters Schmelze, 2026-12-27


@pytest.mark.parametrize(("job", "erz", "vorrat", "dran"), [
    ("Smelting", 4, VORRAT, 3),                         # kein Verisium mehr: das nächste darunter
    ("Smelting", 4, (378, 1462, 0, 0, 0), 1),
    ("Smelting", 0, VORRAT, 0),                         # das gewählte ist noch da
    ("Mining", 4, (379, 524, 282, 1303, 370), 4),
    ("Mining", 4, (0, 0, 0, 0, 0), out.NOTHING),
    ("Smelting", None, VORRAT, out.UNKNOWN),            # Titel ohne Vorlage: Amber oder Bismuth
    ("Smelting", None, (0, 0, 0, 492, 0), 3),           # dann bleibt nur dieses
])
def test_the_ore_a_worker_works_on(job, erz, vorrat, dran) -> None:
    fenster = w.read_workers(_fenster(job, FREI, HIER, vorrat=vorrat, erz=erz))
    assert set(fenster.ores) == {dran} and len(fenster.ores) == len(FREI + HIER)


def test_at_the_blacksmith_every_worker_has_an_ore_of_their_own() -> None:
    """Peter, 2026-12-27: Dannigs Fenster hat je Karte ein Auswahlfeld, und
    wer Verisium hat, schmilzt das wertvollste, das noch da ist."""
    hier = [*HIER, FREI[0], FREI[1]]
    fenster = w.read_workers(_fenster("Smelting", (), hier, vorrat=(309, 1461, 544, 0, 0),
                                      erz=0, namen=(0, 1, 4, 0)))
    assert fenster.ores == (0, 1, 2, 0)
    assert w.read_workers(_fenster("Smelting", (), hier, vorrat=(309, 1461, 544, 92, 0), erz=0,
                                   namen=(0, 1, 4, 3))).ores == (0, 1, 3, out.UNKNOWN)


def test_a_card_whose_ore_is_unreadable_does_not_take_the_one_in_the_title() -> None:
    bild = _fenster("Smelting", (), [*HIER, FREI[0]], vorrat=(309, 1461, 544, 0, 0), erz=0, namen=(1, 1, 1))
    maler = QPainter(bild)
    maler.fillRect(946, 349 + 137 + 48, 60, 26, _grau(5))
    maler.end()
    assert w.read_workers(bild).ores == (1, out.UNKNOWN, 1)


def test_no_ore_where_none_is_worked() -> None:
    assert w.read_workers(_fenster("Farming", FREI, HIER, vorrat=VORRAT)).ores == ()


@pytest.mark.parametrize(("job", "rang", "erz", "je_stunde"), [
    ("Mining", 1, 4, 135), ("Smelting", 4, 4, 367), ("Smelting", 4, 0, 1470),
    ("Smelting", 3, 0, 1110), ("Smelting", 4, 1, 1216), ("Smelting", 3, 1, 918),
    ("Smelting", 4, 2, 980), ("Smelting", 3, 2, 740), ("Farming", 4, 4, 245)])
def test_the_rates_are_those_the_game_shows(job, rang, erz, je_stunde) -> None:
    """Peters Bilder, 2026-12-21 und 2026-12-27; das Spiel rundet anders."""
    assert out.output(job, rang, erz).per_hour == pytest.approx(je_stunde, rel=0.006)


def test_smelting_counts_only_what_the_bar_adds() -> None:
    assert out.output("Smelting", 1).value == 135 * (90 - 22)
    assert out.output("Mining", 1).value == 135 * 22
    assert out.output("Shipping", 5) is out.output("Mapping", 5) is None


def test_a_ship_has_a_name_of_its_own() -> None:
    assert w.read_workers(_fenster("Seavalour", FREI)).job == "Shipping"
    assert w.read_workers(_fenster("Seavalour", FREI[3:])).job == ""        # niemand fährt zur See
    assert w.read_workers(_fenster("Seavalour", FREI, FREI[3:])).job == ""


def test_the_crew_list_in_the_harbour_is_read_too() -> None:
    """Peter, 2026-12-27: "im Harbour sollten wir die Info-Anzeige auch
    aktivieren"."""
    fenster = w.read_workers(_fenster("", FREI, hafen=True))
    assert (fenster.job, fenster.harbour, fenster.ores) == ("Shipping", True, ())
    assert fenster.recruits == _eigene(FREI, False)
    # Von der fünften Karte ist nur der Kopf zu sehen, sie zählt nicht.
    assert len(w.read_workers(_fenster("", [*FREI, FREI[0]], hafen=True)).recruits) == 4
    karte, schild = fenster.row_rect(fenster.recruits[1]), fenster.label_rect(fenster.recruits[1])
    assert (karte.left(), karte.top()) == (725, 444)            # gemessen an Peters Bild
    assert 1117 < schild.left() and karte.top() < schild.top() and schild.bottom() < karte.bottom()
    assert w.read_workers(_fenster("Shipping", FREI)).harbour is False


def test_the_notes_stand_beside_the_workers_window() -> None:
    bild = _fenster("Smelting", FREI, HIER)
    fenster = w.read_workers(bild.scaledToHeight(2880, Qt.TransformationMode.FastTransformation))
    assert fenster.scale == 2 and fenster.job == "Smelting"
    rechts, links = (fenster.label_rect(fenster.recruits[i]) for i in (1, 4))
    assert rechts.left() > 2 * 1700 and links.right() < 2 * 855
    zeile = fenster.row_rect(fenster.recruits[1])
    assert zeile.top() < rechts.top() and rechts.bottom() < zeile.bottom()


def test_an_unknown_symbol_on_a_card_hides_none_of_the_others() -> None:
    """Sonst gälte bei drei Symbolen nur das mittlere."""
    bild = _fenster("Smelting", FREI[:1])
    maler = QPainter(bild)
    maler.fillRect(1498, 351, 34, 34, _grau(TINTE))
    maler.end()
    assert w.read_workers(bild) is None                 # sonst steht nichts darauf
    bild = _fenster("Smelting", FREI[:1], HIER)
    maler = QPainter(bild)
    maler.fillRect(1498, 351, 34, 34, _grau(TINTE))
    maler.end()
    assert w.read_workers(bild).recruits[0].skills == (Skill("", None),)


def test_neither_window_is_taken_for_the_other() -> None:
    assert w.read_workers(_bild(ZEILEN, eigene=EIGENE)) is None
    assert r.read_recruits(_fenster("Smelting", FREI, HIER)) is None


# --- Merken und bewerten ---------------------------------------------------- #

def _miner(lohn: int, rang: int = 1, kosten: int = 300) -> Recruit:
    return Recruit(0, (Skill("Mining", rang),), kosten, lohn)




def test_each_worker_is_remembered_once_and_per_league() -> None:
    assert rl.load() == []
    unklar = _miner(5)._replace(skills=(Skill("Mining", None),))
    assert rl.add("Covens", [_miner(100), _miner(120)._replace(row=1), unklar]) == 2
    assert rl.add("Covens", [_miner(100)._replace(row=4)]) == 0
    assert rl.add("Standard", [_miner(100)]) == 1
    assert rl.load() == [("Covens", _miner(100)), ("Covens", _miner(120)), ("Standard", _miner(100))]
    assert rl.log_path().parent == config.APP_DATA_DIR
    with rl.log_path().open("a", encoding="utf-8") as datei:
        datei.write("kaputt\n")
    assert len(rl.load()) == 3


def test_a_higher_rank_is_compared_by_its_work() -> None:
    """Rang IV für 272 kostet so viel wie Rang I für 100."""
    seen = [_miner(lohn) for lohn in (90, 101, 110, 120, 130)]
    urteil = rl.judge(_miner(272, 4), seen)
    assert urteil.price == pytest.approx(100) and (urteil.cheaper_than, urteil.seen) == (4, 5)
    assert urteil.good
    assert not rl.judge(_miner(110), [*seen, _miner(95)]).good


def test_few_workers_give_a_number_but_no_verdict() -> None:
    urteil = rl.judge(_miner(1), [_miner(100)] * 4)
    assert urteil.share is None and not urteil.good
    assert "only 4 others" in rp.compared(urteil)


def test_a_worker_is_not_compared_with_itself() -> None:
    assert rl.judge(_miner(100)._replace(row=3), [_miner(100), _miner(200)]).seen == 1


def test_an_own_worker_is_neither_remembered_nor_compared_with_itself() -> None:
    eigen = _miner(100)._replace(cost=None, own=True)       # seine Kosten stehen nicht mehr da
    assert rl.add("Covens", [eigen]) == 0
    assert rl.judge(eigen, [_miner(100), _miner(200)]).seen == 1


def test_the_best_job_counts() -> None:
    seen = [_miner(500) for _ in range(5)]
    beide = Recruit(0, (Skill("Shipping", 3), Skill("Mining", 1)), 300, 100)
    assert rl.judge(beide, seen).skill == Skill("Mining", 1)
    assert rl.judge(beide, seen, ("Shipping",)).skill == Skill("Shipping", 3)
    assert rl.judge(beide, seen, ("Farming",)) is None
    assert rl.judge(beide._replace(wage=None), seen) is None


def test_with_few_seen_the_wage_tells_the_job() -> None:
    """Willem Rosholt, Shipping I, Farming I und Mapping I für 907: Beim ersten
    Bild stand "best used for Shipping" da."""
    def einer(job: str, lohn: int) -> Recruit:
        return Recruit(0, (Skill(job, 1),), 300, lohn)
    seen = [einer("Shipping", 384), einer("Farming", 73), einer("Mapping", 663)]
    willem = Recruit(0, tuple(Skill(j, 1) for j in ("Shipping", "Farming", "Mapping")), 2412, 907)
    assert rl.judge(willem, seen).skill.job == "Mapping"


# --- Reiter und Anzeige ------------------------------------------------------- #

class _Taste:
    """Statt einer echten Anmeldung bei Windows."""
    belegt: list[str] = []
    fremd = ""

    def __init__(self, callback, hotkey_id=0) -> None:
        self.active = False

    def register(self, name) -> bool:
        if name == _Taste.fremd:
            return False
        self.active = True
        _Taste.belegt.append(name)
        return True

    def unregister(self) -> None:
        self.active = False


@pytest.fixture
def welt(qapp, monkeypatch):
    """Gebiet, Vordergrund, Maus und Bild von Hand."""
    stand = {"area": rp.AREA_ID, "vorn": True, "maus": False, "esc": False, "bild": _bild(ZEILEN), "hafen": None, "schiffe": None,
             "karten": None}
    monkeypatch.setattr(rp.ports, "read_port", lambda bild: stand["hafen"])
    monkeypatch.setattr(rp.ships, "read_ships", lambda bild: stand["schiffe"])
    monkeypatch.setattr(rp.maps, "read_maps", lambda bild: stand["karten"])
    _Taste.belegt, _Taste.fremd = [], ""
    monkeypatch.setattr(rp, "GlobalHotkey", _Taste)
    monkeypatch.setattr(api, "game_is_foreground", lambda: stand["vorn"])
    monkeypatch.setattr(api, "game_to_screen", lambda rechteck: rechteck)
    monkeypatch.setattr(rp, "left_button_down", lambda: stand["maus"])
    monkeypatch.setattr(rp, "escape_pressed", lambda: stand["esc"])
    monkeypatch.setattr(api, "grab_game_window", lambda bereich=None: stand["bild"])
    return stand


@pytest.fixture
def panel(welt):
    p = rp.RecruitPanel(lambda: "Covens", lambda: welt["area"], lambda: welt["bild"])
    p.show()
    yield p
    p.stop()
    p.close()


def test_one_press_reads_remembers_and_labels_the_rows(panel) -> None:
    panel.read_now()
    assert panel.table.rowCount() == 3 and "3 workers read" in panel.status.text()
    assert len(rl.load()) == 3
    assert not panel.overlay.isHidden() and len(panel.overlay.labels) == 3
    # Der Lohn als Beleg, dass richtig gelesen wurde (Peter, 2026-12-27).
    assert ("<b>Mining V</b> · 840/h<br>472 Verisium/h, 1,778 gold/1k<br>"
            "only 1 other seen so far"
            == panel.overlay.labels[0].text())
    # Das Schild liegt rechts neben den Symbolen und vor den Kosten.
    schild = panel.overlay.labels[1].geometry().translated(panel.overlay.geometry().topLeft())
    assert LINKS + 130 < schild.left() and schild.right() < LINKS + 423
    assert 487 < schild.top() and schild.bottom() < 487 + 83
    panel.read_now()                                    # dieselbe Liste noch einmal
    assert len(rl.load()) == 3


def test_own_workers_get_labels_but_are_no_offers(panel, welt) -> None:
    welt["bild"] = _bild(ZEILEN, eigene=EIGENE)
    panel.read_now()
    assert "5 workers read, 2 of them yours" in panel.status.text()
    assert len(rl.load()) == 3 and panel.table.rowCount() == 3
    farmer = panel.overlay.labels[4]
    assert farmer.text() == "<b>Farming I</b> · 117/h<br>1,300 gold/1k crops<br>" + look.note(look.GOOD, "use first")
    assert DASH_OK in farmer.styleSheet()
    # Es endet vor dem "Idling" der rechten Liste.
    schild = panel.overlay.labels[4].geometry().translated(panel.overlay.geometry().topLeft())
    assert LINKS + 756 + 130 < schild.left() and schild.right() < LINKS + 756 + 355
    # Danach an einer Station: Raulfs Angebote bleiben stehen.
    welt["bild"] = _fenster("Smelting", FREI, HIER)
    panel.read_now()
    assert len(panel.recruits) == len(FREI + HIER) and panel.table.rowCount() == 3
    welt["bild"] = _bild((), eigene=EIGENE)                  # Raulf hat niemanden mehr
    panel.read_now()
    assert panel.table.rowCount() == 0


def test_at_a_station_green_marks_who_belongs_there(panel, welt) -> None:
    welt["bild"] = _fenster("Smelting", FREI, HIER, vorrat=VORRAT, erz=4)
    panel.read_now()
    assert "6 workers read for Smelting" in panel.status.text()
    emelie, stefaan, adam, barnaby, sebire, arjan = panel.overlay.labels
    assert "<b>Smelting IV</b> · 957/h<br>612 Bismuth/h" in emelie.text()     # was er HIER schafft
    for passt, rat in ((arjan, "use first"), (stefaan, "use 2nd</span>"),
                       (sebire, "use 3rd</span>"), (emelie, "use 4th</span>")):
        assert rat in passt.text() and DASH_OK in passt.styleSheet()
        assert "better used" not in passt.text()
    assert "461 Bismuth/h, 1,260 gold/1k" in arjan.text()
    assert "366/h<br>no rank in Smelting<br>best used for Mining V" in adam.text()
    assert "no rank in Smelting" in barnaby.text()
    assert rl.load() == []                              # die eigenen werden nicht gemerkt
    welt["bild"] = _bild(ZEILEN)                        # danach wieder bei Raulf
    panel.read_now()
    assert "no rank in" not in panel.overlay.labels[1].text()


def test_who_costs_much_more_for_the_same_work_is_too_costly(panel, welt) -> None:
    """Peter, 2026-12-27: "so wenig Gold wie möglich auszugeben um den
    maximalen Ertrag zu bekommen"."""
    teuer = ((("Farming", 3),), 417)
    welt["bild"] = _fenster("Farming", [teuer, FREI[3]], ())
    panel.read_now()
    lang, gut = panel.overlay.labels
    assert "⚠\ufe0f too costly, IV at 319/h is cheaper" in lang.text() and DASH_OK not in lang.styleSheet()
    assert "use first" in gut.text() and DASH_OK in gut.styleSheet()


def test_without_ore_it_still_says_who_is_too_expensive(panel, welt) -> None:
    """Peter, 2026-12-27: "Emelie Hutt ist doch viel zu teuer, oder?" — "Unser
    Tool zeigt mir aber einen grünen Rahmen an." Ohne Erz war jeder grün,
    auch der Teuerste, der beim nächsten Erz wieder arbeitet."""
    teuer = ((("Mining", 1),), 835)
    for vorrat, sagt_es in ((dict(vorrat=(0, 0, 0, 0, 0), erz=4), True), ({}, False)):
        welt["bild"] = _fenster("Mining", [FREI[2], teuer], (), **vorrat)
        panel.read_now()
        guenstig, lisanne = panel.overlay.labels
        assert "use first" in guenstig.text() and DASH_OK in guenstig.styleSheet()
        assert "⚠\ufe0f too costly, V at 366/h is cheaper" in lisanne.text()
        assert DASH_OK not in lisanne.styleSheet()
        assert ("No ore left right now" in panel.status.text()) == sagt_es
    # Die Menge steht auch ohne Erz da, für das Erz, das zuerst drankommt.
    welt["bild"] = _fenster("Mining", [teuer], (), vorrat=(0, 0, 0, 0, 0), erz=4)
    panel.read_now()
    assert "135 Verisium/h, 6,185 gold/1k" in panel.overlay.labels[0].text()


def test_an_unknown_ore_shows_no_made_up_amount(panel, welt) -> None:
    welt["bild"] = _fenster("Smelting", (), HIER, vorrat=VORRAT)
    panel.read_now()
    assert "about 23,000 value/h" in panel.overlay.labels[0].text()
    [bild] = text_recognition.unread_dir().glob("*.png")       # daraus kommt die nächste Vorlage
    assert QImage(str(bild)).height() > 122 + 137 + 110


def test_in_the_harbour_everyone_may_sail_but_not_everyone_lowers_the_risk(panel, welt) -> None:
    """Peter, 2026-12-27: "dass man auch fachfremd Schiffe besetzen kann"."""
    welt["bild"] = _fenster("", FREI, hafen=True)
    panel.read_now()
    assert "4 workers read for Shipping" in panel.status.text()
    texte = [label.text() for label in panel.overlay.labels]
    assert "<b>Shipping V</b> · 957/h<br>191 gold per rank" in texte[0]
    assert "no rank in Shipping<br>best used for Farming IV" in texte[3]


def test_a_port_under_the_mouse_is_read_instead_of_the_list(panel, welt) -> None:
    port = ports.Port("Pondium", (ports.Wish("Corn", 0, 70000, 80), ports.Wish("Orgourd", 5, 24000, None)),
                      datetime(2026, 12, 27, 22, 55))
    welt["hafen"] = ports.Found(port, False, QRect(10, 10, 465, 372), QRect(10, 390, 465, 92))
    for bild in (_fenster("", FREI, hafen=True), QImage(2560, 1440, QImage.Format.Format_RGB32)):
        welt["bild"] = bild
        panel.read_now()
        assert "Pondium: 2 favoured resources read, not completely" in panel.status.text()
        [schild] = panel.overlay.labels
        assert schild.text() == ("<b>Corn</b> +80%: not sent yet<br>"
                                 "<b>Orgourd</b> +?: not sent yet")
    assert ports.load("", "Covens") == {"Pondium": port} and panel.recruits == ()
    bilder = sorted(text_recognition.unread_dir().glob("port-*.png"))
    assert len(bilder) == 2 and QImage(str(bilder[0])).width() == 465
    # Bei Raulf und auf der Karte kann keiner offen sein.
    welt["bild"] = _bild(ZEILEN)
    panel.read_now()
    assert "3 workers read" in panel.status.text()


@pytest.mark.parametrize("womit", ["maus", "esc"])
def test_a_click_or_esc_takes_the_labels_away(panel, welt, womit) -> None:
    """Peter, 2026-12-30: "Ich verlasse meistens die verschiedenen Stationen mit 'ESC'"."""
    panel.read_now()
    panel.overlay._geklickt()
    assert not panel.overlay.isHidden()
    welt[womit] = True
    panel.overlay._geklickt()
    assert panel.overlay.isHidden() and not panel.overlay._klick.isActive()


def test_labels_do_not_stay_over_other_programs(panel, welt) -> None:
    panel.read_now()
    welt["vorn"] = False
    panel.overlay._geklickt()
    assert panel.overlay.isHidden()


def test_no_list_says_so_and_keeps_the_last_one(panel, welt) -> None:
    panel.read_now()
    for nichts in (None, QImage(2560, 1440, QImage.Format.Format_RGB32)):
        welt["bild"] = nichts
        panel.read_now()
        assert "No list of workers found" in panel.status.text() and panel.overlay.isHidden()
        assert panel.table.rowCount() == 3


def test_a_row_says_what_could_not_be_read(panel) -> None:
    assert panel._schild(_miner(5)._replace(wage=None))[0] == "the wage could not be read"
    unklar = Recruit(0, (Skill("", 4),), 300, 100)
    assert panel._schild(unklar)[0] == "100/h<br>a job symbol could not be read"


def test_pictures_are_kept_only_when_they_teach_something(panel, welt) -> None:
    welt["bild"] = _bild(ZEILEN[1:2])
    panel.read_now()
    assert not text_recognition.unread_dir().exists()
    welt["bild"] = _bild(ZEILEN)                        # Rang V
    panel.read_now()
    [bild] = text_recognition.unread_dir().glob("*.png")
    assert bild.name.startswith("recruits-")
    assert QImage(str(bild)).width() < 700              # nur die Liste
    bild.unlink()
    panel.read_now()                                    # den kennt es jetzt
    assert not list(text_recognition.unread_dir().glob("*.png"))


def test_an_esc_from_before_does_not_count(panel, welt, monkeypatch) -> None:
    """Windows merkt sich einen Tastendruck, bis jemand danach fragt."""
    gefragt: list[bool] = []
    monkeypatch.setattr(rp, "escape_pressed", lambda: not gefragt and not gefragt.append(True))
    panel.read_now()
    panel.overlay._geklickt()
    assert gefragt and not panel.overlay.isHidden()


def test_the_text_makes_room_for_the_bar(panel) -> None:
    enden = []
    for balken in (None, (1.0, 1.5)):
        panel.overlay.pop([(QRect(0, 0, 175, 73), "<b>gjy</b><br>gjy<br>gjy", look.GOOD, balken)])
        [label] = panel.overlay.labels
        label.bar = None                                # nur der Text wird gemalt
        bild = label.grab().toImage()
        enden.append(max(y for y in range(3, 70) for x in range(5, 170)
                         if bild.pixelColor(x, y).name() != "#14181d"))
    ohne, mit = enden
    assert mit <= ohne - 5 and mit < 73 - 3 - 2 * 4 - 4     # Rand, Strich und Dreieck


def test_the_bar_fits_under_the_text(panel, welt) -> None:
    """Peter, 2026-12-30: "Bau doch auch die Balken ein"."""
    welt["bild"] = _bild(ZEILEN, eigene=EIGENE)
    panel.read_now()
    *raulf, emelie, farmer = panel.overlay.labels
    assert emelie.bar == (pytest.approx(1), pytest.approx(100 / 67))        # ein Drittel
    assert farmer.bar == emelie.bar
    # Bei Raulf ist die Grenze enger, dort kostet das Anwerben.
    assert panel._hinweis(Recruit(0, (Skill("Farming", 1),), 500, 117))[2][1] == pytest.approx(100 / 85)
    welt["bild"] = _fenster("Smelting", FREI, HIER)
    panel.read_now()
    ohne = [label for label in panel.overlay.labels if "no rank in" in label.text()]
    mit = [label for label in panel.overlay.labels if label not in ohne]
    assert [label.bar for label in ohne] == [None] * 2 and all(label.bar for label in mit)
    for label in mit:
        assert label.sizeHint().height() <= label.height(), label.text()
        bild = label.grab().toImage()
        # Die Zeile mitten durch den Balken: links grün, rechts rot.
        y = label.height() - 3 - (4 if label.height() >= 70 else 3)
        links, rechts = bild.pixelColor(14, y), bild.pixelColor(label.width() - 14, y)
        assert links.green() > links.red() and rechts.red() > rechts.green()


@pytest.mark.parametrize(("area", "vorn", "gehoert_uns"), [
    (rp.AREA_ID, True, True), ("", True, True), ("Delve_Main", True, False),
    (rp.AREA_ID, False, False)])
def test_the_key_is_ours_only_in_kingsmarch(panel, welt, area, vorn, gehoert_uns) -> None:
    welt["area"], welt["vorn"] = area, vorn
    panel._taste_abgleichen()
    assert panel._hotkey.active is gehoert_uns


def test_a_taken_key_is_named(panel) -> None:
    _Taste.fremd = "^"
    panel._taste_abgleichen()
    assert "in use" in panel.status.text()


def test_the_key_can_be_chosen_and_is_kept(panel) -> None:
    f8 = gc.custom_key(0, 0x77, "F8")
    panel._taste_fragen = lambda: f8
    panel.key_combo.setCurrentText("Choose a key…")
    assert panel.key_combo.currentData() == f8 and _Taste.belegt == [f8]
    panel._taste_fragen = lambda: ""                    # abgebrochen
    panel.key_combo.setCurrentText("Choose a key…")
    assert panel.key_combo.currentData() == f8
    assert extras.settings().value("extras/kingsmarch/recruit_key") == f8


def test_the_delve_ring_gives_way_only_while_the_window_is_open(welt, qapp) -> None:
    kontext = extras.ExtraContext(parent=None, client_log_path=lambda: None,
                                  current_area=lambda: welt["area"],
                                  account_name=lambda: "Demo#1")
    assert not kingsmarch.wants_key()
    try:
        kingsmarch.open_window(kontext)
        fenster = kingsmarch.current_window()
        assert fenster.recruits._account() == fenster.crew._account() == "Demo#1"
        assert kingsmarch.wants_key()
        welt["area"] = "Delve_Main"
        assert not kingsmarch.wants_key()
        welt["area"] = rp.AREA_ID
        fenster.recruits._taste_abgleichen()
        fenster.tabs.setCurrentIndex(1)
        fenster.close()
        assert not kingsmarch.wants_key() and not fenster.recruits._hotkey.active
        kingsmarch.open_window(kontext)                 # der zuletzt gezeigte Reiter
        assert kingsmarch.current_window().tabs.currentIndex() == 1
    finally:
        kingsmarch.close_window()


def test_the_key_does_not_share_the_registration_of_the_delve_ring() -> None:
    assert gc.GlobalHotkey(lambda: None)._id != rp._HOTKEY_ID
