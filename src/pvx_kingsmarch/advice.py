"""Wen arbeiten lassen, wen nicht: der Vergleich unter den eigenen (§4.86).

Peter, 2026-12-27: "Für mich ist nur von Interesse, so wenig Gold wie möglich
auszugeben um den maximalen Ertrag zu bekommen, zumal die Arbeiter mehr Idle
sind als arbeiten". Wie lange etwas dauert, zählt also nicht, und wer nichts
tut, kostet nichts. Dann soll immer der arbeiten, bei dem dieselbe Arbeit am
wenigsten Gold kostet; eine feste Grenze braucht es nicht.

Beim Schürfen, Schmelzen, Ernten und Entzaubern macht der Rang nur schneller,
verglichen wird der Lohn für gleich viel Arbeit. Beim Segeln und Kartenlaufen
senkt er das Risiko, und die Ränge aller, die zusammen losziehen, zählen
zusammen (poewiki.net). Verglichen wird dort also der Lohn je Rang.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

from pvx_kingsmarch.crew import Worker
from pvx_kingsmarch.look import GOOD, PLAIN, WARN
from pvx_kingsmarch.recruits import TEAM, WORK, Recruit, Skill, work_price

# Eine Mannschaft braucht mehrere, da ist auch der Drittbilligste nicht
# überflüssig. Ist der billigste aber je Rang um ein Drittel billiger, gehört
# jemand nicht dazu (Peter, 2026-12-27: "auch wenn er der einzige 5er ist sollten
# wir ihn nicht benutzen sondern eher nach neuen Arbeitern Ausschau halten";
# 2026-12-29: "überall ein Drittel", für die eigenen wie für Raulfs Angebote).
CREW_SIZE, _TOO_COSTLY = 6, 33
IDLE_FROM = 15          # Prozent: so viel billiger muss ein anderer sein
PAYBACK_HOURS = 24      # so schnell sollen die Kosten fürs Anheuern wieder drin sein


class Place(NamedTuple):
    position: int               # 1 = der billigste
    cheaper: float              # um so viel ist der billigste andere billiger, 0 bis 1
    best: Worker | None         # dieser andere, ``None`` = keiner ist billiger


def _able(skill: Skill, workers: Iterable[Worker]) -> list[tuple[float, Worker]]:
    """Wer dasselbe kann, mit seinem Preis, billigste zuerst."""
    return sorted(((work_price(w.wage, s), w) for w in workers for s in w.skills if s.job == skill.job),
                  key=lambda paar: paar[0])


def place(recruit: Recruit, skill: Skill, workers: Iterable[Worker]) -> Place:
    """Er selbst darf unter den ``workers`` sein: Es zählt nur, wer billiger ist."""
    billiger, preis = _able(skill, workers), work_price(recruit.wage, skill)
    billiger = [paar for paar in billiger if paar[0] < preis]
    if not billiger:
        return Place(1, 0.0, None)
    return Place(1 + len(billiger), 1 - billiger[0][0] / preis, billiger[0][1])


def cheapest(skill: Skill, workers: Iterable[Worker]) -> float | None:
    """Was dieselbe Arbeit beim billigsten eigenen kostet, ``None`` = kann keiner."""
    return next((preis for preis, _w in _able(skill, workers)), None)


def saving(recruit: Recruit, skill: Skill, workers: Iterable[Worker]) -> tuple[float, Worker] | None:
    """So viel Gold spart jede Stunde, die der Neue statt des billigsten eigenen
    arbeitet, für dieselbe Menge. Beim Segeln und Kartenlaufen statt des
    teuersten, der in die Mannschaft gehört. ``None``: Das kann noch keiner,
    oder dort ist noch Platz."""
    eigene = _able(skill, workers)
    if skill.job in TEAM:
        eigene = [paar for paar in eigene if not _too_costly(1 - eigene[0][0] / paar[0])
                  ][CREW_SIZE - 1:]
    if not eigene:
        return None
    preis, bester = eigene[0]
    menge = skill.rank if skill.job in TEAM else WORK[skill.rank - 1]
    return preis * menge - recruit.wage, bester


def _too_costly(billiger: float) -> bool:
    return _percent(billiger) >= _TOO_COSTLY


def limit(skill: Skill) -> int:
    """Ab so viel Prozent, die der billigste eigene billiger ist, taugt einer nicht."""
    return _TOO_COSTLY if skill.job in TEAM else IDLE_FROM


def scale(price: float, skill: Skill, workers: Iterable[Worker]) -> tuple[float, float] | None:
    """Für den Balken (§price_bar): Preis und Grenze als Vielfaches des billigsten
    eigenen, ``None`` = das kann noch keiner."""
    eigen = cheapest(skill, workers)
    return None if eigen is None else (price / eigen, 100 / (100 - limit(skill)))


def fair(recruit: Recruit, skill: Skill, workers: Iterable[Worker]) -> str | None:
    """Ob einer von Raulf taugt, falls man noch jemanden braucht: Eingestellt
    dürfte er arbeiten, die eigenen sind nicht deutlich billiger (§advise).
    Sein Text, sonst ``None``; auch, wenn das noch kein eigener kann."""
    workers = tuple(workers)
    if not _able(skill, workers):
        return None
    platz = place(recruit, skill, workers)
    prozent = _percent(platz.cheaper)
    if prozent >= limit(skill):
        return None
    if skill.job in TEAM and saving(recruit, skill, workers) is None:
        return "OK, crew has room" + (f", best \N{MINUS SIGN}{prozent}%" if prozent else "")
    return f"OK, best \N{MINUS SIGN}{prozent}%" if prozent else "OK, as good as yours"


def overpriced(recruit: Recruit, skill: Skill, workers: Iterable[Worker]) -> int | None:
    """Um so viel Prozent ist der billigste eigene billiger, wenn es mindestens
    ``IDLE_FROM`` sind; sonst ``None``, auch wenn das noch kein eigener kann."""
    prozent = _percent(place(recruit, skill, workers).cheaper)
    return prozent if prozent >= IDLE_FROM else None


def riskier(skill: Skill, bester: Worker) -> bool:
    """Ob der eigene in einem gefährlichen Beruf den höheren Rang hat."""
    return skill.job in TEAM and any(s.job == skill.job and s.rank > skill.rank
                                     for s in bester.skills)


def _ordinal(zahl: int) -> str:
    endung = "th" if zahl % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(zahl % 10, "th")
    return "first" if zahl == 1 else f"{zahl}{endung}"


def _percent(billiger: float) -> int:
    """Gemessen wird, was dasteht."""
    return round(billiger * 100)


def dispensable(recruit: Recruit, workers: Iterable[Worker]) -> bool:
    """Ob ihn niemand mehr braucht (Peter, 2026-12-27: "Infos zum Releasen der
    Worker (Warnung: zu teuer)"): In JEDEM seiner Berufe ist ein anderer
    eigener um mindestens ``IDLE_FROM`` Prozent billiger. Beim Segeln und
    Kartenlaufen ist er zu teuer für die Mannschaft, auch wenn sie dann nicht
    voll ist (Peter, 2026-12-29: "Wenn die zu teuer sind, werden die
    entlassen"), oder sechs mit mindestens seinem Rang sind billiger. Wer für einen Beruf der Billigste ist, bleibt also immer
    übrig, auch wenn man allen Hinweisen auf einmal folgt."""
    workers = tuple(workers)
    def ersetzbar(s: Skill) -> bool:
        preis = work_price(recruit.wage, s)
        if s.job in TEAM and _too_costly(place(recruit, s, workers).cheaper):
            return True
        billiger = sum(_percent(1 - p / preis) >= IDLE_FROM
                       for p, w in _able(s, workers) if p < preis
                       and (s.job not in TEAM or any(a.job == s.job and a.rank >= s.rank for a in w.skills)))
        return billiger >= (CREW_SIZE if s.job in TEAM else 1)
    return bool(recruit.skills) and recruit.complete and all(map(ersetzbar, recruit.skills))


def advise(skill: Skill, platz: Place, kurz: bool = False) -> tuple[str, str]:
    """Text und Farbe (§look): grün arbeiten lassen, gelb stehen lassen. Statt des Namens steht der Lohn des
    Billigeren da, Namen liest das Programm nicht. ``kurz`` für die schmalen
    Schilder über der eigenen Liste bei Raulf."""
    if skill.job in TEAM:
        rest = "" if platz.best is None else f", best \N{MINUS SIGN}{_percent(platz.cheaper)}%"
        if _too_costly(platz.cheaper):
            return "too costly" + rest, WARN
        if platz.position > CREW_SIZE:
            return f"only for a second {'ship' if skill.job == 'Shipping' else 'map'}", PLAIN
        return f"use {_ordinal(platz.position)}{rest}", GOOD
    if platz.best is None:
        return "use first", GOOD
    prozent = _percent(platz.cheaper)
    ton = GOOD if prozent < IDLE_FROM else WARN
    was = "leave idle" if ton == WARN else f"use {_ordinal(platz.position)}"
    return (f"{was}, best \N{MINUS SIGN}{prozent}%" if kurz else
            f"{was}, {platz.best.wage:,}/h is {prozent}% cheaper"), ton


def needed_for(recruit: Recruit, usual: Skill, workers: Iterable[Worker]) -> Skill:
    """Der Beruf, den man bei einem eigenen nennen soll: ``usual``, solange er
    dort arbeiten soll, sonst einer, in dem er gebraucht wird (Peter, 2026-12-27)."""
    workers = tuple(workers)
    plaetze = {s: place(recruit, s, workers) for s in recruit.skills if s.job and s.rank}
    if advise(usual, plaetze[usual])[1] == GOOD:
        return usual
    gebraucht = [s for s, p in plaetze.items() if advise(s, p)[1] == GOOD]
    return min(gebraucht, key=lambda s: (plaetze[s].cheaper, -s.rank), default=usual)
