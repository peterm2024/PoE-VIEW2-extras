"""Alle Tests, auf mehrere Prozesse verteilt, mit dem Werkzeug von PoE-VIEW2:

    ../PoE-VIEW2/.venv/Scripts/python.exe tools/run_tests.py
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys

from _pfade import POE_VIEW2, ROOT

_spec = importlib.util.spec_from_file_location("pv_run_tests", POE_VIEW2 / "tools" / "run_tests.py")
_pv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_pv)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("-j", type=int, help="Anzahl Prozesse (sonst nach freier CPU)")
    optionen, auswahl = parser.parse_known_args()
    prozesse = optionen.j or _pv.choose_processes(os.cpu_count() or 2, _pv.cpu_load())
    sys.exit(_pv.run(auswahl, prozesse, ROOT))
