"""Der Schutz der PoE-VIEW2-Tests gilt auch hier, unverändert: kein Login,
kein Netz, kein Schreiben in den echten Datenordner. Er wird übernommen statt
kopiert, damit er nie veraltet."""

import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from _pfade import POE_VIEW2, ROOT  # noqa: E402

sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location("pv_conftest", POE_VIEW2 / "tests" / "conftest.py")
_pv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_pv)
assert hasattr(_pv, "_isolated_local_state"), "Der Schutz der PoE-VIEW2-Tests heißt anders als gedacht"
globals().update({name: wert for name, wert in vars(_pv).items() if not name.startswith("__")})
