"""Kleine Bauteile, die mehrere Reiter brauchen."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QFrame, QPushButton, QVBoxLayout


def clear(aufbau) -> None:
    while aufbau.count():
        eintrag = aufbau.takeAt(0)
        if eintrag.widget() is not None:
            eintrag.widget().hide()             # sofort weg, gelöscht wird später
            eintrag.widget().deleteLater()


def card() -> tuple[QFrame, QVBoxLayout]:
    rahmen = QFrame()
    rahmen.setObjectName("card")
    rahmen.setStyleSheet("#card { background: palette(base); border: 1px solid palette(mid);"
                         " border-radius: 6px; }")
    innen = QVBoxLayout(rahmen)
    innen.setContentsMargins(12, 8, 12, 10)
    return rahmen, innen


def button(text: str, tun: Callable[[], None], tipp: str = "") -> QPushButton:
    knopf = QPushButton(text)
    knopf.setAutoDefault(False)
    knopf.setToolTip(tipp)
    knopf.clicked.connect(lambda _c=False: tun())
    return knopf


def chip(art: str, namen: dict[str, int], weg: set[str], woher: str) -> QPushButton:
    """Eine Art von Beute zum Wegklicken; ``weg`` merkt sich, was nicht dazugehört."""
    knopf = QPushButton(f"{art} ×{sum(namen.values()):,}" if any(namen) else art)
    knopf.setCheckable(True)
    knopf.setChecked(art not in weg)
    knopf.setAutoDefault(False)
    knopf.toggled.connect(lambda an: (weg.discard if an else weg.add)(art))
    knopf.setToolTip(f"Click if this did not come from {woher}\n"
                     + "\n".join(f"{z:,} × {n}" for n, z in namen.items() if n))
    return knopf
