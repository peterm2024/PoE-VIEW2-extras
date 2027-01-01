"""Lädt die gebauten Dateien so, wie es PoE-VIEW2 tut, und öffnet jedes Modul
aus dem Menü des echten Hauptfensters. Eigener Prozess (``build.check``): Dort
darf ``src`` nicht im Suchpfad liegen, sonst käme das Modul von da.

    python load_check.py <PoE-VIEW2> <leerer Datenordner> <.pvx> …
"""

import os
import shutil
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.stdout.reconfigure(encoding="utf-8")
pv, daten, *dateien = (Path(a) for a in sys.argv[1:])
sys.path[:] = [str(pv)] + [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]

from poe_view import config  # noqa: E402

config.APP_DATA_DIR, config.LOG_DIR = daten, daten / "logs"

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from poe_view import extras  # noqa: E402
from poe_view.extras import loader  # noqa: E402
from poe_view.services import (gem_knowledge, mod_knowledge, passive_tree, token_store,  # noqa: E402
                               unique_variants)

token_store.load_token = lambda: None
for dienst in (gem_knowledge, mod_knowledge, passive_tree, unique_variants):
    dienst.fetch = lambda http=None: False



def _meldung(*args) -> None:
    """Statt eines Fensters, auf das hier niemand klickt: sofort scheitern."""
    print("Meldung:", *(a for a in args if isinstance(a, str)), flush=True)
    os._exit(1)


for art in ("critical", "warning", "information", "question"):
    setattr(QMessageBox, art, _meldung)
QMessageBox.exec = lambda box: _meldung(box.text(), box.informativeText())

app = QApplication([])
loader.folder().mkdir()
for datei in dateien:
    shutil.copy(datei, loader.folder())
for datei in loader.scan():
    assert not datei.problem, (datei.path.name, datei.problem)
    loader.accept(datei)
log = daten / "Client.txt"
log.write_text("2026/12/27 10:00:00 1 abc [INFO Client 1] : You have entered Kingsmarch.\n",
               encoding="utf-8")

from poe_view.ui.main_window import MainWindow  # noqa: E402

win = MainWindow()
win._client_log_path = log
for extra in extras.all_extras():
    modul = sys.modules[f"pvx_{extra.key}"]
    assert ".pvx" in modul.__spec__.origin, modul.__spec__.origin
    win._extra_actions[extra.key].trigger()
    app.processEvents()
    fenster = modul.current_window()
    assert fenster is not None and fenster.isVisible(), extra.key
    win._apply_extras_enabled({extra.key: False})
    assert modul.current_window() is None, extra.key
    win._apply_extras_enabled({extra.key: True})
    print("ok", extra.key)
win._open_help_dialog()
print("help", len(win._help_dialog.topics))
win.close()
