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


class UiAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_selecting_video_populates_diagnosis_and_waveform(self) -> None:
        ffmpeg, _ = binaries()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "speech test.mp4"
            created = subprocess.run(
                [str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x240:r=24", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "1.2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(source)],
                capture_output=True,
                check=False,
            )
            self.assertEqual(created.returncode, 0, created.stderr.decode(errors="replace"))
            window = MainWindow()
            self.addCleanup(window.close)
            window.show()
            window._select_file(source)
            deadline = time.monotonic() + 12
            while window.analysis_thread and window.analysis_thread.isRunning() and time.monotonic() < deadline:
                self.app.processEvents()
                time.sleep(0.05)
            self.app.processEvents()
            self.assertIsNotNone(window.audio_analysis)
            self.assertGreater(len(window.waveform.original.values), 5)
            self.assertTrue(window.process_button.isEnabled())


if __name__ == "__main__":
    unittest.main()
