from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..core.models import WaveformData


class AudioWaveformWidget(QWidget):
    """Paint an interactive original/processed speech waveform."""

    selectionChanged = Signal(float, float)
    seekRequested = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(190)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.original: WaveformData | None = None
        self.enhanced: WaveformData | None = None
        self.enhanced_start = 0.0
        self.selection_start = 0.0
        self.selection_duration = 8.0
        self.playhead = 0.0
        self._drag_start: float | None = None
        self._drag_current: float | None = None

    def set_original(self, data: WaveformData | None) -> None:
        self.original = data
        if data:
            self.selection_start = min(self.selection_start, max(0.0, data.duration - self.selection_duration))
            self.selection_duration = min(self.selection_duration, max(1.0, data.duration))
        self.update()

    def set_enhanced(self, data: WaveformData | None, start_seconds: float = 0.0) -> None:
        self.enhanced = data
        self.enhanced_start = max(0.0, start_seconds)
        self.update()

    def set_selection(self, start_seconds: float, duration_seconds: float) -> None:
        duration = self.duration
        self.selection_start = max(0.0, min(start_seconds, max(0.0, duration - duration_seconds)))
        self.selection_duration = max(1.0, min(duration_seconds, max(1.0, duration)))
        self.update()

    def set_playhead(self, seconds: float) -> None:
        self.playhead = max(0.0, min(seconds, self.duration))
        self.update()

    @property
    def duration(self) -> float:
        return self.original.duration if self.original else 0.0

    def _time_for_x(self, x: float) -> float:
        if self.width() <= 1 or self.duration <= 0:
            return 0.0
        return max(0.0, min(self.duration, (x / self.width()) * self.duration))

    def _x_for_time(self, seconds: float) -> float:
        if self.duration <= 0:
            return 0.0
        return max(0.0, min(float(self.width()), (seconds / self.duration) * self.width()))

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            return
        self._drag_start = self._time_for_x(event.position().x())
        self._drag_current = self._drag_start
        self.set_playhead(self._drag_start)
        event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_start is None:
            return
        self._drag_current = self._time_for_x(event.position().x())
        start = min(self._drag_start, self._drag_current)
        duration = max(1.0, abs(self._drag_current - self._drag_start))
        if self.duration and duration >= self.duration:
            start, duration = 0.0, self.duration
        self.selection_start = start
        self.selection_duration = min(duration, max(1.0, self.duration - start))
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.LeftButton or self._drag_start is None:
            return
        self._drag_current = self._time_for_x(event.position().x())
        start = min(self._drag_start, self._drag_current)
        duration = abs(self._drag_current - self._drag_start)
        if duration < 1.0:
            duration = min(8.0, max(1.0, self.duration - start))
        self.selection_start = max(0.0, min(start, max(0.0, self.duration - duration)))
        self.selection_duration = min(duration, max(1.0, self.duration - self.selection_start))
        self.playhead = self.selection_start
        self.selectionChanged.emit(self.selection_start, self.selection_duration)
        self.seekRequested.emit(self.playhead)
        self._drag_start = None
        self._drag_current = None
        self.update()
        event.accept()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#101a2d"))
        if not self.original or not self.original.values:
            painter.setPen(QColor("#8fa4c5"))
            painter.drawText(self.rect(), Qt.AlignCenter, "Choose a video to view its waveform")
            return
        width = max(1, self.width())
        height = max(1, self.height())
        painter.setPen(QPen(QColor("#263959"), 1))
        for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
            x = fraction * width
            painter.drawLine(QPointF(x, 0), QPointF(x, height))
        painter.drawLine(QPointF(0, height * 0.25), QPointF(width, height * 0.25))
        painter.drawLine(QPointF(0, height * 0.75), QPointF(width, height * 0.75))

        selection_left = self._x_for_time(self.selection_start)
        selection_right = self._x_for_time(self.selection_start + self.selection_duration)
        painter.fillRect(QRectF(selection_left, 0, max(1.0, selection_right - selection_left), height), QColor(59, 130, 246, 30))
        self._draw_wave(painter, self.original.values, QRectF(0, 12, width, height * 0.42), QColor("#79a9ff"), 0.75)
        if self.enhanced and self.enhanced.values:
            left = self._x_for_time(self.enhanced_start)
            right = self._x_for_time(self.enhanced_start + self.enhanced.duration)
            self._draw_wave(painter, self.enhanced.values, QRectF(left, height * 0.55, max(1.0, right - left), height * 0.35), QColor("#48d6a5"), 0.95)
        else:
            painter.setPen(QColor("#7086a8"))
            painter.drawText(QRectF(12, height * 0.55, width - 24, 24), Qt.AlignLeft, "Enhanced preview will appear here")
        playhead_x = self._x_for_time(self.playhead)
        painter.setPen(QPen(QColor("#ffffff"), 2))
        painter.drawLine(QPointF(playhead_x, 0), QPointF(playhead_x, height))

    @staticmethod
    def _draw_wave(painter: QPainter, values: tuple[float, ...], rect: QRectF, color: QColor, opacity: float) -> None:
        if not values or rect.width() <= 0 or rect.height() <= 0:
            return
        painter.setPen(QPen(color, 1.2))
        painter.setOpacity(opacity)
        center = rect.center().y()
        half_height = rect.height() / 2.0
        previous_x = rect.left()
        for index, value in enumerate(values):
            x = rect.left() + (index / max(1, len(values) - 1)) * rect.width()
            amplitude = min(1.0, abs(value)) * half_height
            painter.drawLine(QPointF(x, center - amplitude), QPointF(x, center + amplitude))
            previous_x = x
        painter.setOpacity(1.0)
