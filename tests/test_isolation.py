"""Kein Test schreibt in den echten Datenordner, auch ohne den Schutz je Test."""

import tempfile
from pathlib import Path

from poe_view import config


def test_even_without_the_protection_the_data_folder_is_not_the_real_one(monkeypatch) -> None:
    monkeypatch.undo()
    for ordner in (config.APP_DATA_DIR, config.LOG_DIR):
        assert Path(tempfile.gettempdir()).resolve() in Path(ordner).resolve().parents
