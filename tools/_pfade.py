"""Wo PoE-VIEW2 liegt: daneben (``../PoE-VIEW2``) oder dort, wohin die
Umgebungsvariable ``POEVIEW2`` zeigt. Der Import macht es und ``src``
importierbar, für Tests und Werkzeuge gleich. ``src/shared`` heißt dabei wie in
den gebauten Dateien ``pvx_<key>.shared``, auch dort je Modul eigens geladen."""

from __future__ import annotations

import os
import re
import sys
from importlib.util import spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
SHARED = SRC / "shared"
POE_VIEW2 = Path(os.environ.get("POEVIEW2") or ROOT.parent / "PoE-VIEW2").resolve()

if not (POE_VIEW2 / "poe_view" / "extras" / "api.py").is_file():
    raise SystemExit(f"PoE-VIEW2 nicht gefunden: {POE_VIEW2} (Umgebungsvariable POEVIEW2 setzen)")
for _pfad in (POE_VIEW2, SRC):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))


class _Shared:
    @staticmethod
    def find_spec(name: str, path=None, target=None):
        m = re.fullmatch(r"pvx_\w+\.shared(?:\.(\w+))?", name)
        datei = SHARED / f"{m[1] or '__init__'}.py" if m else None
        if datei is None or not datei.is_file():
            return None
        return spec_from_file_location(name, datei, submodule_search_locations=None if m[1] else [])


sys.meta_path.append(_Shared)
