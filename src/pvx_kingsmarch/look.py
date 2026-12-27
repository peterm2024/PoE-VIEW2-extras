"""Symbole und Farben des Kingsmarch-Fensters (Peter, 2026-12-27: "Bring auch
noch ein bisschen Farbe und Symbole in den Kingsmarch-Bereich").

Eine Farbe heißt überall dasselbe, im Fenster wie auf den Schildern im Spiel:
grün = arbeiten lassen oder anheuern, gelb = stehen lassen, rot = entlassen.
Vor der Farbe steht immer auch ein Symbol, sie sagt also nie allein etwas.
"""

from __future__ import annotations

import html

from poe_view.extras.api import TILE_BAD, TILE_GOOD, TILE_OK, TILE_WARN

GOOD, WARN, BAD, PLAIN = TILE_GOOD, TILE_WARN, TILE_BAD, TILE_OK
# Der Hammer heißt Smelting, das runde Symbol Mapping (§4.84). U+FE0F verlangt
# die bunte Fassung, sonst wären ⛏ und 🗺 schwarze Striche.
JOB_SYMBOLS = {"Mining": "⛏\ufe0f", "Smelting": "🔨", "Farming": "🌾", "Shipping": "⛵",
               "Disenchanting": "🔮", "Mapping": "🗺\ufe0f"}
TONE_SYMBOLS = {GOOD: "✅", WARN: "💤", BAD: "🚪"}
# Auf den dunklen Schildern im Spiel (#14181d), jede mindestens 7 : 1. Die
# Rahmen dürfen dunkler sein, sie sind zwei Pixel breit.
NOTE_COLORS = {GOOD: "#8fcf7c", WARN: "#e6c35c", BAD: "#ff8a7a"}
NOTE_BORDERS = {GOOD: "#6fae5c", WARN: "#a8872f", BAD: "#e0604f", PLAIN: "#5b6470"}


def with_symbol(job: str, text: str = "") -> str:
    return f"{JOB_SYMBOLS.get(job, '')} {text or job}".strip()


def verdict(tone: str, text: str) -> str:
    """Für eine Tabellenzelle: Symbol und Text."""
    return f"{TONE_SYMBOLS[tone]} {text}" if tone in TONE_SYMBOLS else text


def note(tone: str, text: str) -> str:
    """Für ein Schild im Spiel: dasselbe, farbig."""
    if tone not in TONE_SYMBOLS:
        return html.escape(text)
    return f'<span style="color:{NOTE_COLORS[tone]}">{TONE_SYMBOLS[tone]} {html.escape(text)}</span>'
