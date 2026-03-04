"""
Simple launcher — run from the project root:
    python run.py
"""
import sys
import os

# Ensure the project root is on the path regardless of how this file is invoked
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.gui.app import run

if __name__ == "__main__":
    run()
