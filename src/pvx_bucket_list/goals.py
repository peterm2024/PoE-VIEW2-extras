"""Die Ziele als Baum, ohne Oberfläche (§4.105): zählen, abhaken, verschieben,
aus Text lesen und als Text ausgeben.

Gezählt wird nur ganz unten: Ein Ziel mit Unterzielen ist fertig, wenn sie es
sind. Sein eigenes Häkchen gilt erst wieder, wenn es keine mehr hat.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

OPEN, PART, DONE = "open", "part", "done"
ON, ABOVE, BELOW, END = "on", "above", "below", "end"
COLORS = ("green", "yellow", "orange", "red", "purple", "blue", "grey")


@dataclass(eq=False)        # verglichen wird, ob es dasselbe ist, nicht das gleiche
class Goal:
    text: str = ""
    done: bool = False
    note: str = ""
    color: str = ""
    box: bool = True        # False: Überschrift oder Notiz, nichts zum Abhaken
    expanded: bool = True
    children: list[Goal] = field(default_factory=list)


def counted(goal: Goal) -> list[Goal]:
    """Die Ziele, die zählen: die untersten mit Kästchen, sonst es selbst."""
    unten = [g for kind in goal.children for g in counted(kind)]
    return unten or ([goal] if goal.box else [])


def count(goals: list[Goal]) -> tuple[int, int]:
    """(fertig, alle)"""
    alle = [g for goal in goals for g in counted(goal)]
    return sum(g.done for g in alle), len(alle)


def state(goal: Goal) -> str:
    fertig, alle = count([goal])
    return DONE if alle and fertig == alle else PART if fertig else OPEN


def set_done(goal: Goal, done: bool) -> None:
    for g in counted(goal):
        g.done = done


def locate(goals: list[Goal], goal: Goal) -> tuple[list[Goal], int] | None:
    """Die Liste, in der es steht, und seine Stelle darin."""
    for i, g in enumerate(goals):
        if g is goal:
            return goals, i
        if (fund := locate(g.children, goal)) is not None:
            return fund
    return None


def move(goals: list[Goal], goal: Goal, target: Goal | None, where: str) -> bool:
    """Samt Unterzielen dorthin; nicht in sich selbst."""
    if target is not None and (target is goal or locate(goal.children, target)):
        return False
    liste, stelle = locate(goals, goal)
    del liste[stelle]
    insert(goals, goal, target, where)
    return True


def insert(goals: list[Goal], goal: Goal, target: Goal | None, where: str) -> None:
    if target is None or where == END:
        goals.append(goal)
    elif where == ON:
        target.children.append(goal)
        target.expanded = True
    else:
        liste, stelle = locate(goals, target)
        liste.insert(stelle + (where == BELOW), goal)


# --- Speichern ---------------------------------------------------------------- #

def to_json(goal: Goal) -> dict:
    """Nur, was von der Vorgabe abweicht."""
    d: dict = {"text": goal.text}
    for name, vorgabe in (("done", False), ("note", ""), ("color", ""), ("box", True),
                          ("expanded", True)):
        if getattr(goal, name) != vorgabe:
            d[name] = getattr(goal, name)
    if goal.children:
        d["children"] = [to_json(g) for g in goal.children]
    return d


def from_json(d: dict) -> Goal:
    farbe = d.get("color", "")
    return Goal(str(d["text"]), bool(d.get("done", False)), str(d.get("note", "")),
                farbe if farbe in COLORS else "", bool(d.get("box", True)),
                bool(d.get("expanded", True)), [from_json(k) for k in d.get("children", ())])


def fresh(goal: Goal) -> Goal:
    """Dasselbe Ziel für eine neue Liga: nichts ist abgehakt."""
    return Goal(goal.text, False, goal.note, goal.color, goal.box, goal.expanded,
                [fresh(g) for g in goal.children])


# --- Text --------------------------------------------------------------------- #

# "o Maps" und "x Labyrinth" wie in Peters Notizen, dazu "- [x] Labyrinth".
_ZEICHEN = re.compile(r"(?:[-*•]\s+)?(?:\[([ xX]?)\]|([oOxX]))\s+(?=\S)")
_PUNKT = re.compile(r"[-*•]\s+(?=\S)")


def parse(text: str) -> list[Goal]:
    """Eine Zeile je Ziel, eingerückt ist ein Unterziel. Hat irgendeine Zeile
    ein Zeichen zum Abhaken, sind die ohne nur Überschriften."""
    zeilen = [z.expandtabs(4).rstrip() for z in text.splitlines() if z.strip()]
    mit_zeichen = any(_ZEICHEN.match(z.lstrip()) for z in zeilen)
    oben: list[Goal] = []
    stapel: list[tuple[int, Goal]] = []
    for zeile in zeilen:
        inhalt = zeile.lstrip()
        einzug = len(zeile) - len(inhalt)
        if m := _ZEICHEN.match(inhalt):
            ziel = Goal(inhalt[m.end():], (m[1] or m[2] or "").lower() == "x")
        else:
            m = _PUNKT.match(inhalt)
            ziel = Goal(inhalt[m.end():] if m else inhalt, box=not mit_zeichen)
        while stapel and stapel[-1][0] >= einzug:
            stapel.pop()
        (stapel[-1][1].children if stapel else oben).append(ziel)
        stapel.append((einzug, ziel))
    return oben


def to_text(goals: list[Goal], tiefe: int = 0) -> str:
    zeilen = []
    for g in goals:
        zeichen = ("x " if state(g) == DONE else "o ") if g.box else ""
        zeilen.append("  " * tiefe + zeichen + g.text)
        if g.children:
            zeilen.append(to_text(g.children, tiefe + 1))
    return "\n".join(zeilen)
