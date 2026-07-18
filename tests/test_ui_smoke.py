from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.fixsound.ui.main_window import MainWindow


class UiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_main_window_builds_with_presets_and_bilingual_controls(self) -> None:
        window = MainWindow()
        self.addCleanup(window.close)
        window.show()
        self.app.processEvents()
        self.assertEqual(window.preset_combo.count(), 6)
        self.assertTrue(window.process_button.isEnabled())
        self.assertFalse(window.log_edit.isVisible())
        window.log_label.click()
        self.assertTrue(window.log_edit.isVisible())
        self.assertIn(window.language_code, {"ar", "en"})
        window.language_combo.setCurrentIndex(window.language_combo.findData("en"))
        self.assertEqual(window.title_label.text(), "FixSound")
        window.language_combo.setCurrentIndex(window.language_combo.findData("ar"))
        self.assertEqual(window.process_button.text(), "تحسين وتصدير")


if __name__ == "__main__":
    unittest.main()

