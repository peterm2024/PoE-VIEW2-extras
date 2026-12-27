"""Wo PoE-VIEW2 liegt: daneben (``../PoE-VIEW2``) oder dort, wohin die
Umgebungsvariable ``POEVIEW2`` zeigt. Der Import macht es und ``src``
importierbar, für Tests und Werkzeuge gleich."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
POE_VIEW2 = Path(os.environ.get("POEVIEW2") or ROOT.parent / "PoE-VIEW2").resolve()

if not (POE_VIEW2 / "poe_view" / "extras" / "api.py").is_file():
    raise SystemExit(f"PoE-VIEW2 nicht gefunden: {POE_VIEW2} (Umgebungsvariable POEVIEW2 setzen)")
for _pfad in (POE_VIEW2, SRC):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))
