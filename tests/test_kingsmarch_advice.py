"""Wen arbeiten lassen, wen anheuern: der Vergleich mit den eigenen (§4.86)."""

from __future__ import annotations

from datetime import datetime

import pytest

from pvx_kingsmarch import advice as ad
from pvx_kingsmarch import crew_panel as cp
from pvx_kingsmarch import crew, look
from pvx_kingsmarch import recruit_log as rl
from pvx_kingsmarch import recruit_panel as rp
from pvx_kingsmarch.price_bar import BAR_ROLE, position
from pvx_kingsmarch.recruits import Recruit, Skill


def _w(lohn: int, *skills: tuple[str, int], works: str = "", number: int = 0) -> crew.Worker:
    return crew.Worker(tuple(Skill(*s) for s in skills), lohn, works,
                       datetime(2026, 12, 27, 5, 0), "", number=number)


def _rat(w: crew.Worker, alle: list[crew.Worker]):
    return ad.advise(w.skills[0], ad.place(w.recruit, w.skills[0], alle))


KONTO = "TestAccount#1234"
ARJAN, STEFAAN = _w(581, ("Smelting", 3), ("Farming", 1)), _w(592, ("Smelting", 3))
SEBIRE, EMELIE = _w(840, ("Smelting", 4)), _w(957, ("Smelting", 4))
SCHMELZER = [EMELIE, SEBIRE, ARJAN, STEFAAN]


def test_the_cheapest_for_the_same_work_comes_first(monkeypatch) -> None:
    """Rang IV kostet 840, schafft aber auch mehr als III für 581. Zu teuer wird
    man erst ab einem Drittel (Peter, 2026-12-30: "Ich könnte sie trotzdem noch
    einsetzen, solange ich keine anderen Arbeiter habe")."""
    assert [_rat(w, SCHMELZER) for w in (ARJAN, STEFAAN, SEBIRE, EMELIE)] == [
        ("use first", look.GOOD), ("use 2nd, 581/h is 2% cheaper", look.GOOD),
        ("use 3rd, 581/h is 8% cheaper", look.GOOD), ("use 4th, 581/h is 19% cheaper", look.GOOD)]
    monkeypatch.setattr(ad, "_TOO_COSTLY", 19)                      # gemessen wird, was dasteht
    assert _rat(EMELIE, SCHMELZER) == ("too costly, 581/h is 19% cheaper", look.WARN)


def test_mappers_are_compared_by_wage_per_rank_too() -> None:
    """Peter, 2026-12-27: "Bitte stelle alles so um"."""
    vier, teuer, eins = (_w(1789, ("Mapping", 4)), _w(2322, ("Mapping", 4)), _w(868, ("Mapping", 1)))
    alle = [teuer, vier, eins]
    assert _rat(vier, alle) == ("use first", look.GOOD)
    assert _rat(teuer, alle) == ("use 2nd, best \N{MINUS SIGN}23%", look.GOOD)
    assert _rat(eins, alle) == ("too costly, best \N{MINUS SIGN}48%", look.WARN)
    assert _rat(_w(660, ("Mapping", 1)), alle) == ("use 3rd, best \N{MINUS SIGN}32%", look.GOOD)
    assert _rat(_w(668, ("Mapping", 1)), alle) == ("too costly, best \N{MINUS SIGN}33%", look.WARN)
    sechs = [_w(400 + i, ("Mapping", 1)) for i in range(6)]
    assert _rat(_w(450, ("Mapping", 1)), sechs) == ("spare, six are cheaper", look.PLAIN)


def test_a_ship_needs_a_crew_so_nobody_is_sent_away() -> None:
    a, b = _w(284, ("Shipping", 4)), _w(417, ("Shipping", 4))
    assert _rat(b, [a, b]) == ("use 2nd, best \N{MINUS SIGN}32%", look.GOOD)
    sieben = [_w(100 + i, ("Shipping", 1)) for i in range(7)]
    assert _rat(sieben[5], sieben)[1] == look.GOOD
    assert _rat(sieben[6], sieben) == ("spare, six are cheaper", look.PLAIN)


# Peters Seeleute vom Foto, 2026-12-27, (Lohn, Rang), nach Lohn je Rang. Der
# fünfte und sechste nahmen 111 und 366, seit 2026-12-29 wären sie damit zu teuer.
SEELEUTE = [_w(lohn, ("Shipping", rang)) for lohn, rang in
            ((284, 4), (254, 3), (288, 3), (417, 4), (104, 1), (315, 3), (957, 5), (840, 2))]


def test_a_high_rank_does_not_excuse_any_wage() -> None:
    """Peter, 2026-12-27: "Emelie Hutt kostet viel zu viel im Verhältnis zu David
    Calmesnil, auch wenn er der einzige 5er ist sollten wir ihn nicht benutzen"."""
    urteile = [_rat(w, SEELEUTE) for w in SEELEUTE]
    assert urteile[0] == ("use first", look.GOOD) and urteile[5][1] == look.GOOD
    assert urteile[6] == ("too costly, best \N{MINUS SIGN}63%", look.WARN)
    assert urteile[7][1] == look.WARN
    # Auch wenn an Bord noch Platz wäre.
    assert _rat(SEELEUTE[6], [SEELEUTE[0], SEELEUTE[6]])[1] == look.WARN
    # Dann kann er auch gehen, obwohl Rang V sonst keiner hat.
    assert [ad.dispensable(w.recruit, SEELEUTE) for w in SEELEUTE] == [False] * 6 + [True] * 2


def test_your_own_who_are_too_costly_can_go(panel) -> None:
    """Peter, 2026-12-29, zu Mapping I für 842/h bei fünf Kartenläufern: "Wenn
    die zu teuer sind, werden die entlassen"."""
    teuer = _w(842, ("Shipping", 1), ("Mapping", 1))
    laeufer = [_w(1789, ("Mapping", 4)), _w(1836, ("Mapping", 3)), _w(627, ("Mapping", 1)), teuer]
    alle = [*laeufer, SEELEUTE[0]]
    assert [ad.dispensable(w.recruit, alle) for w in alle] == [False, False, False, True, False]
    # Der einzige Seemann bleibt, wie teuer er als Kartenläufer auch ist.
    assert not ad.dispensable(teuer.recruit, laeufer)
    panel._eigene, panel._alle_da = tuple(alle), True
    schild, ton = panel._schild(teuer.recruit)
    assert "release: too costly" in schild and ton == look.BAD


def test_a_new_sailor_is_measured_against_the_last_of_the_crew() -> None:
    def spart(lohn: int, rang: int, eigene=SEELEUTE):
        return ad.saving(_offen(2500, lohn, ("Shipping", rang)), Skill("Shipping", rang), eigene)
    assert spart(300, 4) == (pytest.approx(120), SEELEUTE[5])       # 105 je Rang mal vier
    assert spart(400, 5)[0] == pytest.approx(125)
    assert spart(957, 5)[0] < 0                     # nicht gegen Emelie, die fährt ja nicht mit
    assert spart(300, 4, [*SEELEUTE[:5], SEELEUTE[6]]) is None      # an Bord ist noch Platz


def test_an_equal_one_does_not_count_as_cheaper() -> None:
    zwilling = STEFAAN._replace(number=1)
    assert ad.place(STEFAAN.recruit, STEFAAN.skills[0], [STEFAAN]) == ad.Place(1, 0.0, None)
    assert _rat(STEFAAN, [STEFAAN, zwilling]) == ("use first", look.GOOD)
    angebot = Recruit(0, STEFAAN.skills, 3000, 592)
    assert ad.saving(angebot, angebot.skills[0], [STEFAAN]) == (pytest.approx(0), STEFAAN)


@pytest.mark.parametrize(("zahl", "wort"), [(1, "first"), (2, "2nd"), (3, "3rd"), (4, "4th"),
                                            (11, "11th"), (12, "12th"), (21, "21st")])
def test_places_are_counted_in_english(zahl: int, wort: str) -> None:
    assert ad._ordinal(zahl) == wort


# --- Raulfs Angebote ----------------------------------------------------------- #

@pytest.fixture
def panel(qapp):
    p = rp.RecruitPanel(lambda: "Covens", lambda: "", lambda: None, account=lambda: KONTO)
    p._eigene = (_w(111, ("Farming", 1)), _w(91, ("Mining", 1)), _w(1789, ("Mapping", 4)), ARJAN)
    yield p
    p.close()


MINUS = "\N{MINUS SIGN}"


def _offen(kosten: int, lohn: int, *skills: tuple[str, int]) -> Recruit:
    return Recruit(0, tuple(Skill(*s) for s in skills), kosten, lohn)


@pytest.mark.parametrize(("angebot", "text", "stufe"), [
    (_offen(504, 73, ("Farming", 1)), "saves 38/h, cost back after 14 h", look.GOOD),
    (_offen(1200, 73, ("Farming", 1)), "saves 38/h, cost back after 32 h", look.FAIR),
    # Rang IV schafft 2,72-mal so viel, dafür nähme der eigene 302.
    (_offen(1730, 333, ("Farming", 4)), "OK", look.FAIR),
    (_offen(1730, 302, ("Farming", 4)), "OK, as good as yours", look.FAIR),
    (_offen(1730, 200, ("Farming", 4)), "saves 102/h, cost back after 17 h", look.GOOD),
    (_offen(600, 127, ("Mining", 1)), "don't hire", look.SKIP),
    (_offen(6000, 1500, ("Mapping", 4)), "OK, crew has room", look.FAIR),         # sechs passen
    (_offen(6000, 2567, ("Mapping", 4)), "OK, crew has room", look.FAIR),
    # Peters Fall: durchschnittlich für Raulf, aber weit über dem eigenen.
    (_offen(6247, 3807, ("Mapping", 5)), "don't hire", look.SKIP),
    (_offen(6000, 3700, ("Mapping", 4)), "don't hire", look.SKIP),    # aber so nicht
    (_offen(1200, 200, ("Disenchanting", 1)), "first one seen", look.PLAIN),
])
def test_an_offer_is_measured_against_your_cheapest(panel, angebot, text, stufe) -> None:
    schild, ton = panel._schild(angebot)
    assert schild.split("<br>")[-1] == look.note(ton, text) and ton == stufe
    # Den Abstand zeigt der Balken, wenn einer der eigenen den Beruf kann.
    skill = angebot.skills[0]
    assert panel._hinweis(angebot)[2] == ad.scale(rl.work_price(angebot.wage, skill), skill, panel._eigene,
                                                   own=False)
    assert (panel._hinweis(angebot)[2] is None) == (skill.job == "Disenchanting")


def test_a_new_mapper_is_measured_against_the_last_of_the_team(panel) -> None:
    panel._eigene = tuple(_w(400 * rang, ("Mapping", rang)) for rang in (1, 2, 3, 4)) + (
        _w(1789, ("Mapping", 4)), _w(1840, ("Mapping", 4)))
    for angebot, text, ton in (
            (_offen(6000, 1500, ("Mapping", 4)), "saves 340/h, cost back after 18 h", look.GOOD),
            (_offen(2490, 800, ("Mapping", 2)), "saves 120/h, but more risk", look.FAIR),
            (_offen(6000, 2322, ("Mapping", 4)), "OK", look.FAIR),
            (_offen(6000, 3300, ("Mapping", 4)), "don't hire", look.SKIP)):
        schild, stufe = panel._schild(angebot)
        assert stufe == ton and schild.endswith(look.note(ton, text))
        assert f"{angebot.wage / angebot.skills[0].rank:,.0f} gold per rank" in schild


def test_who_is_far_too_expensive_gets_a_red_frame(panel) -> None:
    """Peter, 2026-12-29, zu zwei Angeboten bei Raulf: "mit rotem Rand. ... Die
    beiden wären Geldverschwendung". Segeln könnte die eine, nur viel zu teuer."""
    panel._eigene = tuple(_w(lohn, ("Shipping", rang)) for lohn, rang in (
        (284, 4), (254, 3), (288, 3), (388, 4), (417, 4), (366, 3))) + (
        _w(91, ("Mining", 1)), _w(581, ("Smelting", 3)), _w(1789, ("Mapping", 4)))
    schild, ton = panel._schild(_offen(3032, 838, ("Shipping", 4), ("Mining", 2), ("Smelting", 1),
                                       ("Mapping", 1)))
    assert ton == look.SKIP and schild.startswith("<b>Shipping IV</b>")
    assert schild.endswith(look.note(look.SKIP, "don't hire"))
    assert panel._schild(_offen(2374, 1023, ("Smelting", 1), ("Mapping", 1)))[1] == look.SKIP
    panel._offers_in, panel.offers = "Covens", (_offen(2374, 1023, ("Smelting", 1)),)
    crew.add(KONTO, "Covens", [crew.Seen(_w(581, ("Smelting", 3)).recruit, None, _bildchen())], 1)
    panel.refresh()
    zelle = panel.table.item(0, 0)
    assert zelle.text() == "❌ don't hire"          # der Abstand steht im Balken
    assert zelle.foreground().color().name() == rp.tone_color(panel.table, look.BAD)


def test_red_only_when_every_job_was_compared(panel) -> None:
    """Ein Beruf, den noch keiner kann, oder ein unlesbarer spricht gegen Rot."""
    panel._eigene = (_w(91, ("Mining", 1)), _w(111, ("Farming", 1)))
    teuer = 300
    assert panel._schild(_offen(900, teuer, ("Mining", 1), ("Farming", 1)))[1] == look.SKIP
    neu = _offen(900, teuer, ("Mining", 1), ("Disenchanting", 1))
    assert panel._schild(neu)[1] != look.SKIP
    assert panel._schild(_offen(900, teuer, ("Mining", 1), ("", 1)))[1] != look.SKIP


def test_the_job_a_recruit_can_keep_up_in_is_named(panel) -> None:
    """Beim Mining viel zu teuer, beim Farming fast so billig wie die eigenen."""
    panel._gesehen = [_offen(1, 900 + i, ("Mining", 1)) for i in range(6)]      # da wirkt er billig
    schild, ton = panel._schild(_offen(662, 127, ("Farming", 1), ("Mining", 1)))
    assert schild.startswith("<b>Farming I</b>") and ton == look.FAIR
    assert schild.endswith(look.note(look.FAIR, "OK"))


def test_a_job_nobody_of_yours_has_is_measured_against_the_other_offers(panel) -> None:
    panel._eigene = ()
    panel._gesehen = [_offen(1, lohn, ("Mining", 1)) for lohn in (80, 90, 110, 120, 130, 140)]
    for lohn, ton in ((85, look.GOOD), (100, look.FAIR), (125, look.PLAIN)):
        schild, stufe = panel._schild(_offen(500, lohn, ("Mining", 1)))
        assert stufe == ton and "cheaper than" in schild, lohn


def test_dark_green_is_its_own_frame_and_readable_in_the_table(panel) -> None:
    """Peter, 2026-12-29: "einen dunkelgrünen Rahmen für die Worker, die OK sind"."""
    rahmen = {t: f for t, f in look.NOTE_BORDERS.items() if t != look.SKIP}     # rot wie BAD
    assert len(set(rahmen.values())) == len(rahmen) == 5
    panel._offers_in = "Covens"
    crew.add(KONTO, "Covens", [crew.Seen(_w(111, ("Farming", 1)).recruit, None, _bildchen())], 1)
    panel.offers = (_offen(504, 111, ("Farming", 1)),)
    panel.refresh()
    zelle = panel.table.item(0, 0)
    assert zelle.text() == "👌 OK, as good as yours"
    assert zelle.foreground().color().name() == rp.tone_color(panel.table, look.GOOD)


def test_the_usual_price_of_a_team_job_is_per_rank() -> None:
    gesehen = [_offen(1, 1789, ("Mapping", 4)), _offen(1, 868, ("Mapping", 1)),
               _offen(1, 272, ("Mining", 4))]
    assert rl.prices(gesehen, "Mapping") == [pytest.approx(447.25), 868]
    assert rl.prices(gesehen, "Mining") == [pytest.approx(100)]


def test_the_job_that_pays_back_first_is_named(panel) -> None:
    """Beim Mining bringt er nichts, beim Farming spart er."""
    schild, ton = panel._schild(_offen(300, 95, ("Mining", 1), ("Farming", 1)))
    assert schild.startswith("<b>Farming I</b>") and ton == look.GOOD


def test_with_nobody_of_your_own_the_usual_price_decides(panel) -> None:
    panel._gesehen = [_offen(900, 300 + i, ("Disenchanting", 1)) for i in range(5)]
    schild, ton = panel._schild(_offen(1200, 200, ("Disenchanting", 1)))
    assert "cheaper than 5 of 5" in schild and ton == look.GOOD


def test_a_station_says_more_than_the_narrow_notes_at_raulf(panel) -> None:
    teuer = _w(170, ("Farming", 1)).recruit
    assert (panel._schild(teuer)[0]
            == "<b>Farming I</b> · 170/h<br>1,889 gold/1k crops<br>"
            + look.note(look.WARN, "too costly"))
    panel._station = "Farming"
    assert panel._schild(teuer)[0].endswith(
        "90 Zanthimum/h, 1,889 gold/1k<br>" + look.note(look.WARN, "too costly, 111/h is cheaper"))


def test_who_is_cheapest_here_is_not_sent_elsewhere(panel) -> None:
    beides = _w(100, ("Mining", 2), ("Farming", 1)).recruit
    panel._station = "Farming"
    assert panel._schild(beides)[0].endswith(look.note(look.GOOD, "use first"))
    panel._eigene = (_w(50, ("Farming", 1)),)
    assert panel._schild(beides)[0].endswith("50/h is cheaper</span><br>better used for Mining II")


def test_the_offers_stand_there_best_first(panel) -> None:
    """Peter, 2026-12-29: "was seh ich da und was hilft es mir?" Nur Raulfs
    Angebote, das Urteil vorn, daneben der eigene Vergleich."""
    crew.add(KONTO, "Covens", [crew.Seen(w.recruit, None, _bildchen()) for w in (
        _w(111, ("Farming", 1)), _w(1789, ("Mapping", 4)))], 2)
    panel._offers_in = "Covens"
    panel.offers = (_offen(6247, None, ("Mapping", 5)), _offen(6247, 3807, ("Mapping", 5)),
                    _offen(2000, 230, ("Farming", 1)), _offen(700, 121, ("Farming", 1)),
                    _offen(900, 200, ("Mining", 1)), _offen(504, 73, ("Farming", 1)))
    panel.refresh()
    zeilen = [[panel.table.item(z, s).text() for s in (0, 3, 4, 6, 7)] for z in range(6)]
    assert zeilen == [
        ["✅ saves 38/h, cost back after 14 h", "504", "73", "73", "111"],
        ["👌 OK", "700", "121", "121", "111"],
        ["first one seen", "900", "200", "200", "nobody yet"],
        ["❌ don't hire", "6,247", "3,807", "761 per rank", "447 per rank"],
        ["❌ don't hire", "2,000", "230", "230", "111"],
        ["the wage could not be read", "6,247", "?", "", ""]]
    # Und der Balken: Preis und Grenze als Vielfaches des billigsten eigenen.
    balken = [panel.table.item(z, rp.BAR_COL).data(BAR_ROLE) for z in range(6)]
    assert balken[2] is balken[5] is None               # nichts zu vergleichen
    for z, (preis, grenze) in {0: (73 / 111, 100 / 85), 1: (121 / 111, 100 / 85),
                               3: (3807 / 5 / (1789 / 4), 100 / 67), 4: (230 / 111, 100 / 85)}.items():
        assert balken[z] == pytest.approx((preis, grenze))
        assert (balken[z][0] > balken[z][1]) is panel.table.item(z, 0).text().startswith("❌")


def test_the_bar_goes_from_cheap_to_dear() -> None:
    """Peter, 2026-12-29: "[_|______] mit links billig und rechts teuer"."""
    assert [position(v) for v in (0.1, 0.5, 1, 2, 4, 14)] == pytest.approx([0, 0, 1 / 3, 2 / 3, 1, 1])


def test_the_bar_is_painted_with_its_line_and_its_limit(panel) -> None:
    panel._offers_in, panel.offers = "Covens", (_offen(2000, 222, ("Farming", 1)),)
    crew.add(KONTO, "Covens", [crew.Seen(_w(111, ("Farming", 1)).recruit, None, _bildchen())], 1)
    panel.refresh()
    panel.table.setColumnWidth(rp.BAR_COL, 136)
    platz = panel.table.visualRect(panel.table.model().index(0, rp.BAR_COL))
    bild = panel.table.viewport().grab().toImage()
    reihe = [bild.pixelColor(platz.left() + x, platz.center().y()) for x in range(platz.width())]
    gruen = [x for x, f in enumerate(reihe) if f.green() > f.red() + 20]
    rot = [x for x, f in enumerate(reihe) if f.red() > f.green() + 20]
    strich = [x for x, f in enumerate(reihe) if f == panel.table.palette().text().color()]
    assert max(gruen) < min(rot) and abs(min(rot) - (8 + 120 * position(100 / 85))) < 3
    assert min(rot) < strich[0] and abs(strich[0] - (8 + 116 * 2 / 3)) < 3 and len(strich) in (3, 4, 5)
    # Das Dreieck über dem billigsten eigenen, bei einem Drittel.
    text = panel.table.palette().text().color()
    dreieck = [x for x in range(platz.width())
               if bild.pixelColor(platz.left() + x, platz.center().y() - 12) == text]
    assert len(dreieck) >= 4 and abs(sum(dreieck) / len(dreieck) - (10 + 116 / 3)) < 1.5


def test_the_cheapest_wage_of_every_rank_stands_side_by_side(panel) -> None:
    """Peter, 2026-12-29: "könnten wir für jeden Rang nebeneinander stellen"."""
    rl.add("Covens", [_offen(i, lohn, ("Farming", rang)) for i, (lohn, rang) in enumerate(
        ((203, 1), (90, 1), (300, 1), (217, 3), (624, 4)))])
    crew.add(KONTO, "Covens", [crew.Seen(_w(111, ("Farming", 1)).recruit, None, _bildchen())], 1)
    panel.refresh()
    zeile = rp.JOBS.index("Farming")
    zellen = [panel.price_table.item(zeile, s) for s in range(1, 6)]
    assert [z.text() for z in zellen] == ["90", "–", "217", "624", "–"]
    assert [z.font().bold() for z in zellen] == [True, False, False, False, False]      # 90 < 217 / 2,05
    assert zellen[0].toolTip() == ("Farming I: 3 seen\nhalf of them asked for more than 203/h\n"
                                   "your cheapest: 111/h")
    assert zellen[1].toolTip() == "Farming II: 0 seen"
    assert not any(panel.price_table.item(0, s).font().bold() for s in range(1, 6))


def _bildchen():
    from PySide6.QtGui import QImage
    return QImage(160, 34, QImage.Format.Format_RGB32)


# --- Entlassen ------------------------------------------------------------------ #

def _segler(*loehne: int, rang: int = 3):
    return [_w(lohn, ("Shipping", rang)) for lohn in loehne]


def test_only_who_is_replaceable_in_every_job_can_go() -> None:
    """Peter, 2026-12-27: "Infos zum Releasen der Worker (Warnung: zu teuer)"."""
    teuer, billig = _w(2322, ("Smelting", 4), ("Farming", 3)), _w(1500, ("Smelting", 4))
    farmer = _w(319, ("Farming", 4))
    assert ad.dispensable(teuer.recruit, [teuer, billig, farmer])
    assert not ad.dispensable(teuer.recruit, [teuer, billig])           # der einzige Farmer
    assert not ad.dispensable(billig.recruit, [teuer, billig, farmer])


def test_a_little_dearer_is_no_reason_to_release() -> None:
    """Peter, 2026-12-30, zu sechs von sieben Untätigen: "Die rechte Seite soll ich
    zum Großteil releasen. stimmt das? Bin mir nicht sicher..." """
    eigene = [_w(129, ("Mining", 2)), _w(217, ("Farming", 3)), SEELEUTE[0], _w(186, ("Disenchanting", 1))]
    untaetig = [_w(102, ("Mining", 1)), _w(104, ("Mining", 1)), _w(279, ("Mining", 4), ("Farming", 3)),
                _w(366, ("Mining", 5), ("Shipping", 3)), _w(232, ("Shipping", 1), ("Disenchanting", 1)),
                _w(237, ("Shipping", 2), ("Mining", 1), ("Disenchanting", 1))]
    alle = eigene + untaetig
    assert not any(ad.dispensable(w.recruit, alle) for w in alle)
    # Genau ein Drittel, wie es dasteht: 86 gegen 128 und 129 je Arbeitsstunde.
    assert [ad.dispensable(_w(lohn, ("Mining", 1)).recruit, eigene) for lohn in (126, 130)] == [False, True]


def test_the_job_someone_suits_best_is_named(panel) -> None:
    """Der billigste Seemann kann auch schmelzen, und das tun andere billiger."""
    emelie = _w(957, ("Shipping", 5), ("Smelting", 4))
    alle = [emelie, *SCHMELZER[1:], _w(800, ("Shipping", 4))]
    schiff, schmelze = emelie.skills
    assert ad.needed_for(emelie.recruit, schmelze, alle) == schiff
    assert ad.needed_for(ARJAN.recruit, ARJAN.skills[0], alle) == ARJAN.skills[0]
    assert not ad.dispensable(emelie.recruit, alle)
    # Beim Schmelzen hat er mehr Vergleichswerte und wäre dort der bessere Kauf.
    panel._gesehen = [_offen(900, 3000 + i, ("Smelting", 4)) for i in range(5)]
    panel._eigene = tuple(alle)
    schild, ton = panel._schild(emelie.recruit)
    assert schild.startswith("<b>Shipping V</b> · 957/h<br>191 gold per rank") and "use first" in schild
    assert ton == look.GOOD


def test_the_note_on_a_ship_says_what_to_do_instead(panel) -> None:
    emelie = _w(957, ("Shipping", 5), ("Smelting", 4))
    schmelzer = _w(581, ("Smelting", 4))
    panel._station = "Shipping"
    for eigene, rat in (([*SEELEUTE[:6], emelie, schmelzer], "six others are cheaper"),
                        ([*SEELEUTE[:5], emelie, schmelzer], "better hire a replacement"),
                        ([*SEELEUTE[:6], emelie], "better used for Smelting IV")):
        panel._eigene = tuple(eigene)
        schild, ton = panel._schild(emelie.recruit)
        assert "191 gold per rank" in schild and "too costly" in schild and ton == look.WARN
        assert schild.split("<br>")[-1] == rat
    # An der Mine: nirgends gut, also wird auch kein anderer Beruf empfohlen.
    panel._station = "Mining"
    emelie = _w(957, ("Shipping", 5), ("Smelting", 4), ("Mining", 4))
    panel._eigene = (*SEELEUTE[:6], emelie, schmelzer, _w(91, ("Mining", 1)))
    assert panel._schild(emelie.recruit)[0].endswith("too costly, I at 91/h is cheaper</span>")
    panel._station = ""
    panel._eigene = tuple(SEELEUTE)
    for lohn, text, ton in ((300, "saves 120/h, cost back after 21 h", look.GOOD),
                            (600, "don't hire", look.SKIP)):
        schild = panel._schild(_offen(2500, lohn, ("Shipping", 4)))
        assert schild[1] == ton and schild[0].endswith(look.note(ton, text))
    assert "75 gold per rank" in panel._schild(_offen(2500, 300, ("Shipping", 4)))[0]


def test_a_note_never_loses_its_end(qapp) -> None:
    """Peters Foto: "use 3rd, 254/h is 12% cheape"."""
    from PySide6.QtCore import QRect
    schilder = rp.RecruitOverlay()
    platz = QRect(0, 0, 420, 85)
    schilder.pop([(platz, "use first", look.GOOD),
                  (platz.translated(0, 90), "use 3rd, 1,254/h is 12% cheaper than that", look.GOOD)], 4)
    kurz, lang = schilder.labels
    assert lang.sizeHint().width() <= 420 and lang.font().pixelSize() < kurz.font().pixelSize()
    assert kurz.font().pixelSize() == round(85 * 0.157)
    schilder.hide()


def test_a_seventh_sailor_is_spare_but_need_not_go(panel) -> None:
    """Peter, 2026-12-30: "Was meinst du mit 'only for a second ship'?" Der Grund
    steht deshalb dabei, im Spiel wie in der Tabelle."""
    teurer, sechs = _w(900, ("Shipping", 3)), _segler(700, 701, 702, 703, 704, 705)
    assert _rat(teurer, [teurer, *sechs])[0] == "spare, six are cheaper"
    assert not ad.dispensable(teurer.recruit, [teurer, *sechs])
    panel._eigene = (teurer, *sechs)
    assert panel._schild(teurer.recruit)[0].endswith("<br>spare, six are cheaper")
    crew.add(KONTO, "Covens", [crew.Seen(w.recruit, None, _bildchen()) for w in (teurer, *sechs)], 7)
    tabelle = cp.CrewPanel(lambda: "Covens", lambda: KONTO)
    texte = [tabelle.table.item(z, cp.VERDICT_COL).text() for z in range(7)]
    assert texte.count("spare, six are cheaper") == 1
    tabelle.close()


def test_following_every_note_leaves_someone_for_each_job(monkeypatch) -> None:
    monkeypatch.setattr(ad, "_TOO_COSTLY", 1)
    alle = [_w(100 + 37 * i, (("Mining", "Shipping", "Mapping")[i % 3], 1 + i % 5),
               ("Smelting", 1 + i % 4)) for i in range(24)]
    bleibt = [w for w in alle if not ad.dispensable(w.recruit, alle)]
    assert 0 < len(bleibt) < len(alle)
    assert {(s.job) for w in bleibt for s in w.skills} == {s.job for w in alle for s in w.skills}


def test_the_note_at_raulf_says_release_only_when_all_are_read(panel) -> None:
    teuer = _w(170, ("Farming", 1))
    for soll, ton in ((3, look.WARN), (2, look.BAD)):       # jemand fehlt noch / alle da
        crew.add(KONTO, "Covens", [crew.Seen(w.recruit, None, _bildchen())
                                   for w in (teuer, _w(111, ("Farming", 1)))], soll)
        panel.refresh()
        schild, stufe = panel._schild(teuer.recruit)
        assert stufe == ton and ("release: too costly" in schild) is (ton == look.BAD)
    panel._station = "Farming"                              # der Knopf dafür ist bei Raulf
    schild, stufe = panel._schild(teuer.recruit)
    assert "too costly, 111/h" in schild and "release at Raulf" in schild and stufe == look.WARN
    # Auch an einer Station, deren Beruf er gar nicht kann.
    panel._station = "Mining"
    schild, stufe = panel._schild(teuer.recruit)
    assert "no rank in Mining" in schild and "release at Raulf" in schild and stufe == look.PLAIN
    assert "best used" not in schild
    panel._station = ""
