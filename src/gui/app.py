import sys
from PyQt6.QtWidgets import QApplication
from qt_ui_kit import apply_theme
from .main_window import MainWindow

def run() -> None:
    app = QApplication(sys.argv)
    apply_theme(app)
    window = MainWindow()
    window.show()
    code = app.exec()
    # Destroy the window before the QApplication: when the application is
    # released first, PyQt can segfault at interpreter exit (seen with the kit theme).
    window.deleteLater()
    app.processEvents()
    sys.exit(code)
