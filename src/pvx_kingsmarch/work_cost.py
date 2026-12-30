"""Was das Erz an einer Station noch kostet, und wie lange es dauert (§4.102).

Peter, 2026-12-30: "Wir könnten so eine Kostenrechnung auch im Spiel einführen".
Die Zeit zeigt das Spiel selbst ("All work complete in"), das Gold nicht.
Ein Rang macht nur schneller: Wer doppelt so schnell ist, ist halb so lange
beschäftigt. Mehr Leute kosten also nur den Unterschied zwischen ihren Preisen.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from pvx_kingsmarch.look import GOOD, TONE_SYMBOLS
from pvx_kingsmarch.output import ORES
from pvx_kingsmarch.recruits import WORK


class Hand(NamedTuple):
    rank: int
    wage: int


def work_hours(amounts: Sequence[int]) -> float:
    """So lange hätte einer mit Rang I daran zu tun."""
    return sum(menge / erz.rate for menge, erz in zip(amounts, ORES, strict=True))


def estimate(amounts: Sequence[int], hands: Sequence[Hand]) -> tuple[float, float]:
    """Gold und Stunden, bis alles weg ist, wenn diese Leute daran arbeiten."""
    stunden = work_hours(amounts) / sum(WORK[h.rank - 1] for h in hands)
    return stunden * sum(h.wage for h in hands), stunden


def _dauer(stunden: float) -> str:
    minuten = max(round(stunden * 60), 1)
    return f"{minuten} min" if minuten < 60 else f"{minuten // 60} h {minuten % 60:02} min"


def note(amounts: Sequence[int], here: Sequence[Hand], more: Sequence[Hand]) -> str:
    """Der Hinweis unter der Liste; ``more``: wer noch dazu könnte. "" = nichts
    zu tun, oder es ist niemand da."""
    if not amounts or not any(amounts):
        return ""
    def zeile(leute: Sequence[Hand]) -> str:
        gold, stunden = estimate(amounts, leute)
        return f"about {round(gold, -1 if gold >= 100 else 0):,.0f} gold, {_dauer(stunden)}"
    zeilen = [f"as it is: {zeile(here)}"] if here else []
    if more:
        zeilen.append(f"with {len(more)} {'more ' if here else ''}{TONE_SYMBOLS[GOOD]}: "
                      f"{zeile([*here, *more])}")
    return "<br>".join(["<b>All the ore here</b>", *zeilen]) if zeilen else ""
