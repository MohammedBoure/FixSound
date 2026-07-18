from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

if __package__:
    from .ui.main_window import MainWindow
else:
    # Also support `python app.py` when working inside src/fixsound.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from fixsound.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("FixSound")
    app.setOrganizationName("MohammedBoure")
    app.setApplicationVersion("0.2.0")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())