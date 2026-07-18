from __future__ import annotations

import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.fixsound.core.ffmpeg import binaries
from src.fixsound.ui.main_window import MainWindow


class UiAudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_audio_source_uses_audio_export_mode(self) -> None:
        ffmpeg, _ = binaries()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "voice source.wav"
            created = subprocess.run(
                [str(ffmpeg), "-y", "-f", "lavfi", "-i", "sine=frequency=240:sample_rate=48000", "-t", "1.2", "-c:a", "pcm_s16le", str(source)],
                capture_output=True,
                check=False,
            )
            self.assertEqual(created.returncode, 0, created.stderr.decode(errors="replace"))
            window = MainWindow()
            self.addCleanup(window.close)
            window._select_file(source)
            deadline = time.monotonic() + 12
            while window.analysis_thread and window.analysis_thread.isRunning() and time.monotonic() < deadline:
                self.app.processEvents()
                time.sleep(0.05)
            self.app.processEvents()
            self.assertIsNotNone(window.selected_asset)
            self.assertEqual(window.selected_asset.kind, "audio")
            self.assertEqual(window.output_kind_combo.count(), 1)
            self.assertEqual(window.output_kind_combo.currentData(), "audio")
            self.assertEqual(window.preset_combo.count(), 6)
            self.assertTrue(window.process_button.isEnabled())


if __name__ == "__main__":
    unittest.main()
