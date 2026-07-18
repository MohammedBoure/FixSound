from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("FixSound")
    app.setOrganizationName("MohammedBoure")
    app.setApplicationVersion("0.1.0")
    window = MainWindow()
    window.show()
    return app.exec()

