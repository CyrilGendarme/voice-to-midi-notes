# gui package

# qt_ui_kit lives in the libs/tkinter-ui-kit git submodule: make it importable
# when it was not pip-installed (same fallback as run.py, for `python -m src.main`).
import sys as _sys
from pathlib import Path as _Path

_UI_KIT_DIR = _Path(__file__).resolve().parents[2] / "libs" / "tkinter-ui-kit"
if _UI_KIT_DIR.is_dir() and str(_UI_KIT_DIR) not in _sys.path:
    _sys.path.insert(0, str(_UI_KIT_DIR))
