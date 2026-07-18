from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QLabel, QListWidget, QListWidgetItem, QWidget


class PeakMeterWidget(QWidget):
    """Compact stereo-style peak meter driven by the analyzed/playback level."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(34)
        self.setMinimumHeight(120)
        self._level = -60.0

    def set_level(self, dbfs: float | None) -> None:
        self._level = max(-60.0, min(0.0, dbfs if dbfs is not None else -60.0))
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor("#151b25"))
        bar = QRectF(8, 8, max(4.0, self.width() - 16), max(10.0, self.height() - 26))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#28313e"))
        painter.drawRoundedRect(bar, 3, 3)
        fraction = (self._level + 60.0) / 60.0
        filled = QRectF(bar.left(), bar.bottom() - (bar.height() * fraction), bar.width(), bar.height() * fraction)
        painter.setBrush(QColor("#3bd6a0") if self._level < -6 else QColor("#f5b84b") if self._level < -2 else QColor("#ef6b73"))
        painter.drawRoundedRect(filled, 3, 3)
        painter.setPen(QPen(QColor("#718096"), 1))
        painter.drawText(QRectF(0, self.height() - 17, self.width(), 14), Qt.AlignCenter, f"{self._level:.0f}")


class MediaBinList(QListWidget):
    """A styled list host for the one-track media bin."""

    def add_asset(self, path: str, kind: str, duration: str) -> QListWidgetItem:
        item = QListWidgetItem(f"{path}\n{kind}  •  {duration}")
        item.setToolTip(path)
        self.addItem(item)
        return item


class MetricLabel(QLabel):
    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("metricCard")
        self.setProperty("metricTitle", title)
        self.setText(f"{title}\n—")
        self.setWordWrap(True)
