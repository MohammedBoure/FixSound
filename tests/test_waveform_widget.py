from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from src.fixsound.core.models import WaveformData
from src.fixsound.ui.waveform_widget import AudioWaveformWidget


class WaveformWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_selection_and_playhead_follow_waveform_input(self) -> None:
        widget = AudioWaveformWidget()
        widget.resize(400, 190)
        widget.set_original(WaveformData(10.0, 48000, tuple([0.4] * 100)))
        widget.set_enhanced(WaveformData(2.0, 48000, tuple([0.2] * 20)), 3.0)
        widget.set_selection(2.0, 4.0)
        widget.set_playhead(4.0)
        self.assertEqual(widget.duration, 10.0)
        self.assertEqual(widget.selection_start, 2.0)
        self.assertEqual(widget.selection_duration, 4.0)
        self.assertEqual(widget.playhead, 4.0)

    def test_drag_emits_a_time_selection(self) -> None:
        widget = AudioWaveformWidget()
        widget.resize(400, 190)
        widget.set_original(WaveformData(10.0, 48000, tuple([0.4] * 100)))
        received: list[tuple[float, float]] = []
        widget.selectionChanged.connect(lambda start, duration: received.append((start, duration)))
        widget.show()
        self.app.processEvents()
        press = QMouseEvent(QEvent.MouseButtonPress, QPointF(40, 80), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        release = QMouseEvent(QEvent.MouseButtonRelease, QPointF(200, 80), Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        widget.mousePressEvent(press)
        widget.mouseReleaseEvent(release)
        self.assertEqual(len(received), 1)
        self.assertAlmostEqual(received[0][0], 1.0, delta=0.2)
        self.assertAlmostEqual(received[0][1], 4.0, delta=0.2)


if __name__ == "__main__":
    unittest.main()
