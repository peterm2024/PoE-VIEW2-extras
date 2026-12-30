"""Symbole und Farben des Kingsmarch-Fensters (Peter, 2026-12-27: "Bring auch
noch ein bisschen Farbe und Symbole in den Kingsmarch-Bereich").

Eine Farbe heißt überall dasselbe, im Fenster wie auf den Schildern im Spiel:
grün = arbeiten lassen oder anheuern, dunkelgrün = in Ordnung, falls man noch
jemanden braucht, gelb = Achtung, bei den eigenen: hier zu teuer, rot = entlassen oder nicht anheuern.
Vor der Farbe steht immer auch ein Symbol, sie sagt also nie allein etwas.
"""

from __future__ import annotations

import html

from poe_view.extras.api import TILE_BAD, TILE_GOOD, TILE_OK, TILE_WARN

GOOD, WARN, BAD, PLAIN = TILE_GOOD, TILE_WARN, TILE_BAD, TILE_OK
# Bei Raulf: spart kein Gold, ist aber nicht teurer als die eigenen (Peter,
# 2026-12-29: "einen dunkelgrünen Rahmen für die Worker, die OK sind. Falls ich
# noch welche benötige").
FAIR = "fair"
# Bei Raulf: viel teurer als die eigenen (Peter, 2026-12-29: "mit rotem Rand. ...
# Die beiden wären Geldverschwendung. Lieber noch weitere Male neu rollen").
SKIP = "skip"
# Der Hammer heißt Smelting, das runde Symbol Mapping (§4.84). U+FE0F verlangt
# die bunte Fassung, sonst wären ⛏, 🗺 und ⚠ schwarze Striche.
JOB_SYMBOLS = {"Mining": "⛏\ufe0f", "Smelting": "🔨", "Farming": "🌾", "Shipping": "⛵",
               "Disenchanting": "🔮", "Mapping": "🗺\ufe0f"}
TONE_SYMBOLS = {GOOD: "✅", FAIR: "👌", WARN: "⚠\ufe0f", BAD: "🚪", SKIP: "❌"}
# Auf den dunklen Schildern im Spiel (#14181d), jede mindestens 7 : 1. Die
# Rahmen dürfen dunkler sein, sie sind zwei Pixel breit; das dunkle Grün hat
# 3,3 : 1 und zum hellen einen Abstand von ΔE 20.
NOTE_COLORS = {GOOD: "#8fcf7c", FAIR: "#6dbb7c", WARN: "#e6c35c", BAD: "#ff8a7a", SKIP: "#ff8a7a"}
NOTE_BORDERS = {GOOD: "#6fae5c", FAIR: "#1f7a2e", WARN: "#a8872f", BAD: "#e0604f", SKIP: "#e0604f",
                PLAIN: "#5b6470"}


def table_tone(tone: str) -> str:
    """Für die Schrift in einer Tabelle, dort gibt es nur die Farben von PoE-VIEW2."""
    return {FAIR: GOOD, SKIP: BAD}.get(tone, tone)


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
