"""
Simple launcher — run from the project root:
    python run.py
"""
import sys
import os

# Ensure the project root is on the path regardless of how this file is invoked
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Shared UI kit (qt_ui_kit) lives in the libs/tkinter-ui-kit git submodule. Make it
# importable even when it was not pip-installed (pip install -e ./libs/tkinter-ui-kit[qt]).
_UI_KIT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "libs", "tkinter-ui-kit")
if os.path.isdir(_UI_KIT_DIR) and _UI_KIT_DIR not in sys.path:
    sys.path.insert(0, _UI_KIT_DIR)

from src.gui.app import run

if __name__ == "__main__":
    run()
