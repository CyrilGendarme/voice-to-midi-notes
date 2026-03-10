import sys
from PyQt6.QtWidgets import QApplication
from .styles.theme import DARK_THEME
from .main_window import MainWindow

def run() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_THEME)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
