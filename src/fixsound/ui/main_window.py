from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QSettings, QThread, Qt, QUrl, QObject, Signal, Slot
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidgetItem, QMainWindow,
    QMessageBox, QPushButton, QProgressBar, QScrollArea, QSlider, QSplitter,
    QTextEdit, QToolButton, QVBoxLayout, QWidget,
)

from ..core.analysis import AnalysisError, analyze_audio, cached_waveform
from ..core.engines import DeepFilterEngine
from ..core.media import AudioExportRequest, MediaAsset, MediaError, inspect_media, default_audio_output_path
from ..core.models import AudioAnalysis, AudioSettings, MediaInfo, PreviewRequest
from ..core.presets import PRESETS, VOICEOVER_PROFILES, get_preset, get_voiceover_profile
from ..core.preview import PreviewError, remove_preview, render_preview
from ..core.processor import ProcessingCancelled, ProcessingError, media_info, output_path_for
from ..core.audio_processor import MediaProcessor
from .styles import DARK_STYLESHEET, LIGHT_STYLESHEET
from .studio_widgets import MediaBinList, MetricLabel, PeakMeterWidget
from .waveform_widget import AudioWaveformWidget


TEXT = {
    "en": {
        "subtitle": "Local voiceover enhancement studio",
        "import": "Import media",
        "export": "Export",
        "theme": "Light theme",
        "language": "Language",
        "media_bin": "Media Bin",
        "add_media": "Add media",
        "remove": "Remove",
        "metadata": "Metadata",
        "no_media": "Import an audio or video file to begin.",
        "editor": "Waveform Timeline",
        "wave_hint": "Drag across the waveform to audition a section. Blue = original, green = enhanced.",
        "diagnosis": "Audio diagnosis",
        "profile": "Voiceover profile",
        "auto": "Auto Enhance",
        "natural": "Voiceover Natural",
        "broadcast": "Voiceover Broadcast",
        "interview": "Clean Interview",
        "repair": "Strong Noise Repair",
        "speech": "Speech clarity",
        "inspector": "Inspector",
        "engine": "Processing engine",
        "engine_auto": "Smart / automatic",
        "engine_pro": "Professional DeepFilterNet",
        "engine_fast": "Fast FFmpeg",
        "noise": "Noise reduction",
        "presence": "Speech presence",
        "compressor": "Compression",
        "deesser": "De-esser",
        "target": "Target LUFS",
        "dry_wet": "Original mix",
        "hum": "Remove electrical hum",
        "dynamic": "Dynamic EQ",
        "declip": "Repair clipping",
        "normalizer": "Speech normalizer",
        "loudnorm": "Loudness normalization",
        "limiter": "True-peak limiter",
        "preview": "Preview",
        "start": "Start (s)",
        "duration": "Duration (s)",
        "original": "Original",
        "enhanced": "Enhanced",
        "play": "Play / Pause",
        "stop": "Stop",
        "compare": "A / B",
        "output": "Export",
        "output_kind": "Output",
        "audio_only": "Audio only",
        "video": "Enhanced video",
        "format": "Format",
        "wav": "WAV 24-bit",
        "mp3": "MP3 320 kbps",
        "mp4": "MP4 video",
        "path": "Output path",
        "browse": "Browse",
        "improve": "Enhance and export",
        "cancel": "Cancel",
        "ready": "Ready",
        "choose_file": "Choose an audio or video file first.",
        "analyzing": "Analyzing audio...",
        "analysis_pending": "Waiting for audio analysis...",
        "previewing": "Rendering preview...",
        "preview_ready": "Preview ready",
        "error": "Error",
        "log": "Activity log",
        "success": "Export complete",
        "cancelled": "Processing cancelled.",
        "engine_ready": "Professional engine ready",
        "engine_missing": "Professional engine unavailable; fast fallback is available.",
        "no": "no",
        "yes": "yes",
    },
    "ar": {
        "subtitle": "\u0627\u0633\u062a\u0648\u062f\u064a\u0648 \u0645\u062d\u0644\u064a \u0644\u062a\u062d\u0633\u064a\u0646 \u0627\u0644\u062a\u0639\u0644\u064a\u0642 \u0627\u0644\u0635\u0648\u062a\u064a",
        "import": "\u0627\u0633\u062a\u064a\u0631\u0627\u062f \u0645\u0644\u0641",
        "export": "\u062a\u0635\u062f\u064a\u0631",
        "theme": "\u0627\u0644\u0645\u0638\u0647\u0631 \u0627\u0644\u0641\u0627\u062a\u062d",
        "language": "\u0627\u0644\u0644\u063a\u0629",
        "media_bin": "\u0645\u0643\u062a\u0628\u0629 \u0627\u0644\u0645\u0644\u0641\u0627\u062a",
        "add_media": "\u0625\u0636\u0627\u0641\u0629 \u0645\u0644\u0641",
        "remove": "\u062d\u0630\u0641",
        "metadata": "\u0627\u0644\u0645\u0639\u0644\u0648\u0645\u0627\u062a",
        "no_media": "\u0627\u0633\u062a\u064a\u0631\u062f \u0645\u0644\u0641 \u0635\u0648\u062a \u0623\u0648 \u0641\u064a\u062f\u064a\u0648 \u0644\u0644\u0628\u062f\u0621.",
        "editor": "\u0627\u0644\u0645\u0648\u062c\u0629 \u0627\u0644\u0635\u0648\u062a\u064a\u0629",
        "wave_hint": "\u0627\u0633\u062d\u0628 \u0641\u0648\u0642 \u0627\u0644\u0645\u0648\u062c\u0629 \u0644\u0645\u0639\u0627\u064a\u0646\u0629 \u062c\u0632\u0621. \u0627\u0644\u0623\u0632\u0631\u0642 \u0623\u0635\u0644\u064a \u0648\u0627\u0644\u0623\u062e\u0636\u0631 \u0645\u062d\u0633\u0646.",
        "diagnosis": "\u062a\u0634\u062e\u064a\u0635 \u0627\u0644\u0635\u0648\u062a",
        "profile": "\u0646\u0645\u0637 \u0627\u0644\u062a\u0639\u0644\u064a\u0642",
        "auto": "\u062a\u062d\u0633\u064a\u0646 \u0630\u0643\u064a",
        "natural": "\u062a\u0639\u0644\u064a\u0642 \u0637\u0628\u064a\u0639\u064a",
        "broadcast": "\u062a\u0639\u0644\u064a\u0642 \u0625\u0630\u0627\u0639\u064a",
        "interview": "\u0645\u0642\u0627\u0628\u0644\u0629 \u0646\u0642\u064a\u0629",
        "repair": "\u0625\u0635\u0644\u0627\u062d \u0636\u0648\u0636\u0627\u0621 \u0642\u0648\u064a",
        "speech": "\u0648\u0636\u0648\u062d \u0627\u0644\u0643\u0644\u0627\u0645",
        "inspector": "\u0627\u0644\u0625\u0639\u062f\u0627\u062f\u0627\u062a",
        "engine": "\u0645\u062d\u0631\u0643 \u0627\u0644\u0645\u0639\u0627\u0644\u062c\u0629",
        "engine_auto": "\u0630\u0643\u064a / \u062a\u0644\u0642\u0627\u0626\u064a",
        "engine_pro": "\u0627\u062d\u062a\u0631\u0627\u0641\u064a DeepFilterNet",
        "engine_fast": "\u0633\u0631\u064a\u0639 FFmpeg",
        "noise": "\u0625\u0632\u0627\u0644\u0629 \u0627\u0644\u0636\u0648\u0636\u0627\u0621",
        "presence": "\u062d\u0636\u0648\u0631 \u0627\u0644\u0643\u0644\u0627\u0645",
        "compressor": "\u0627\u0644\u0636\u0637\u063a\u0637",
        "deesser": "\u062a\u0642\u0644\u064a\u0644 \u0627\u0644\u0633\u064a\u0646 \u0648\u0627\u0644\u0634\u064a\u0646",
        "target": "\u0645\u0633\u062a\u0647\u062f\u0641 LUFS",
        "dry_wet": "\u0645\u0632\u062c \u0627\u0644\u0623\u0635\u0644\u064a",
        "hum": "\u0625\u0632\u0627\u0644\u0629 \u0627\u0644\u0637\u0646\u064a\u0646",
        "dynamic": "EQ \u062f\u064a\u0646\u0627\u0645\u064a\u0643\u064a",
        "declip": "\u0625\u0635\u0644\u0627\u062d \u0627\u0644\u0642\u0635\u0645",
        "normalizer": "\u0645\u0648\u062d\u062f \u0627\u0644\u0643\u0644\u0627\u0645",
        "loudnorm": "\u0645\u0648\u0627\u0632\u0646\u0629 \u0645\u0633\u062a\u0648\u0649 \u0627\u0644\u0635\u0648\u062a",
        "limiter": "\u0645\u0627\u0646\u0639 \u0627\u0644\u0642\u0635\u0645",
        "preview": "\u0645\u0639\u0627\u064a\u0646\u0629",
        "start": "\u0627\u0644\u0628\u062f\u0627\u064a\u0629 (\u062b)",
        "duration": "\u0627\u0644\u0645\u062f\u0629 (\u062b)",
        "original": "\u0627\u0644\u0623\u0635\u0644\u064a",
        "enhanced": "\u0645\u062d\u0633\u0646",
        "play": "\u062a\u0634\u063a\u064a\u0644 / \u0625\u064a\u0642\u0627\u0641",
        "stop": "\u0625\u064a\u0642\u0627\u0641",
        "compare": "\u0645\u0642\u0627\u0631\u0646\u0629 A / B",
        "output": "\u0627\u0644\u062a\u0635\u062f\u064a\u0631",
        "output_kind": "\u0627\u0644\u0646\u0648\u0639",
        "audio_only": "\u0635\u0648\u062a \u0641\u0642\u0637",
        "video": "\u0641\u064a\u062f\u064a\u0648 \u0645\u062d\u0633\u0646",
        "format": "\u0627\u0644\u0635\u064a\u063a\u0629",
        "wav": "WAV \u0628\u062c\u0648\u062f\u0629 24-bit",
        "mp3": "MP3 \u0628\u0645\u0639\u062f\u0644 320 kbps",
        "mp4": "\u0641\u064a\u062f\u064a\u0648 MP4",
        "path": "\u0645\u0633\u0627\u0631 \u0627\u0644\u0625\u062e\u0631\u0627\u062c",
        "browse": "\u0627\u062e\u062a\u064a\u0627\u0631",
        "improve": "\u062a\u062d\u0633\u064a\u0646 \u0648\u062a\u0635\u062f\u064a\u0631",
        "cancel": "\u0625\u0644\u063a\u0627\u0621",
        "ready": "\u062c\u0627\u0647\u0632",
        "choose_file": "\u0627\u062e\u062a\u0631 \u0645\u0644\u0641 \u0635\u0648\u062a \u0623\u0648 \u0641\u064a\u062f\u064a\u0648 \u0623\u0648\u0644\u0627\u064b.",
        "analyzing": "\u062c\u0627\u0631\u064d \u062a\u062d\u0644\u064a\u0644 \u0627\u0644\u0635\u0648\u062a...",
        "analysis_pending": "\u062c\u0627\u0631\u064d \u0627\u0646\u062a\u0638\u0627\u0631 \u062a\u062d\u0644\u064a\u0644 \u0627\u0644\u0635\u0648\u062a...",
        "previewing": "\u062c\u0627\u0631\u064d \u0625\u0646\u0634\u0627\u0621 \u0627\u0644\u0645\u0639\u0627\u064a\u0646\u0629...",
        "preview_ready": "\u0627\u0644\u0645\u0639\u0627\u064a\u0646\u0629 \u062c\u0627\u0647\u0632\u0629",
        "error": "\u062e\u0637\u0623",
        "log": "\u0633\u062c\u0644 \u0627\u0644\u0646\u0634\u0627\u0637",
        "success": "\u0627\u0643\u062a\u0645\u0644 \u0627\u0644\u062a\u0635\u062f\u064a\u0631",
        "cancelled": "\u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0645\u0639\u0627\u0644\u062c\u0629.",
        "engine_ready": "\u0627\u0644\u0645\u062d\u0631\u0643 \u0627\u0644\u0627\u062d\u062a\u0631\u0627\u0641\u064a \u062c\u0627\u0647\u0632",
        "engine_missing": "\u0627\u0644\u0645\u062d\u0631\u0643 \u0627\u0644\u0627\u062d\u062a\u0631\u0627\u0641\u064a \u063a\u064a\u0631 \u0645\u062a\u0648\u0641\u0631\u061b \u0627\u0644\u0648\u0636\u0639 \u0627\u0644\u0633\u0631\u064a\u0639 \u0645\u062a\u0627\u062d.",
        "no": "\u0644\u0627",
        "yes": "\u0646\u0639\u0645",
    },
}


class AnalysisWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, input_path: Path, cancel_event: threading.Event) -> None:
        super().__init__()
        self.input_path, self.cancel_event = input_path, cancel_event

    @Slot()
    def run(self) -> None:
        try:
            self.finished.emit(analyze_audio(self.input_path, cancel_event=self.cancel_event))
        except Exception as exc:
            self.failed.emit(str(exc))


class PreviewWorker(QObject):
    finished = Signal(str, str)
    failed = Signal(str, str)

    def __init__(self, request: PreviewRequest, cancel_event: threading.Event) -> None:
        super().__init__()
        self.request, self.cancel_event = request, cancel_event

    @Slot()
    def run(self) -> None:
        try:
            self.finished.emit(str(render_preview(self.request, cancel_event=self.cancel_event)), self.request.kind)
        except Exception as exc:
            self.failed.emit(str(exc), self.request.kind)


class ProcessingWorker(QObject):
    progress = Signal(int)
    message = Signal(str)
    finished = Signal(object)
    failed = Signal(str, bool)

    def __init__(self, request: AudioExportRequest, cancel_event: threading.Event) -> None:
        super().__init__()
        self.request, self.cancel_event = request, cancel_event
        self.processor = MediaProcessor()

    @Slot()
    def run(self) -> None:
        try:
            result = self.processor.export(
                self.request,
                progress=lambda value: self.progress.emit(int(value * 100)),
                message=self.message.emit,
                cancel_event=self.cancel_event,
            )
            self.finished.emit(result)
        except ProcessingCancelled as exc:
            self.failed.emit(str(exc), True)
        except Exception as exc:
            self.failed.emit(str(exc), False)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.settings_store = QSettings("MohammedBoure", "FixSound")
        self.language_code = str(self.settings_store.value("language", "ar"))
        self.theme_code = str(self.settings_store.value("theme", "dark"))
        self.selected_path: Path | None = None
        self.selected_asset: MediaAsset | None = None
        self.selected_info: MediaInfo | None = None
        self.audio_analysis: AudioAnalysis | None = None
        self.analysis_thread: QThread | None = None
        self.analysis_worker: AnalysisWorker | None = None
        self.analysis_cancel_event: threading.Event | None = None
        self.preview_thread: QThread | None = None
        self.preview_worker: PreviewWorker | None = None
        self.preview_cancel_event: threading.Event | None = None
        self.original_preview_path: Path | None = None
        self.enhanced_preview_path: Path | None = None
        self.current_preview_kind = "enhanced"
        self.processing_thread: QThread | None = None
        self.processing_worker: ProcessingWorker | None = None
        self.processing_cancel_event: threading.Event | None = None
        self._close_requested = False

        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(1.0)
        self.media_player = QMediaPlayer(self)
        self.media_player.setAudioOutput(self.audio_output)
        self._build_ui()
        self._restore_settings()
        self._apply_theme()
        self.retranslate_ui()
        self.setAcceptDrops(True)
        self.media_player.positionChanged.connect(self._preview_position_changed)
        self.media_player.durationChanged.connect(self._preview_duration_changed)
        self.media_player.positionChanged.connect(self._update_meter)
        self._refresh_engine_status()

    def _build_ui(self) -> None:
        self.setMinimumSize(1080, 720)
        self.resize(1400, 880)
        page = QWidget()
        page.setObjectName("studioPage")
        root_layout = QVBoxLayout(page)
        root_layout.setContentsMargins(14, 12, 14, 12)
        root_layout.setSpacing(10)

        topbar = QFrame()
        topbar.setObjectName("studioTopbar")
        top_layout = QHBoxLayout(topbar)
        top_layout.setContentsMargins(14, 11, 14, 11)
        top_layout.setSpacing(10)
        self.brand_mark = QLabel("FS")
        self.brand_mark.setObjectName("brandMark")
        self.brand_mark.setAlignment(Qt.AlignCenter)
        self.brand_mark.setFixedSize(42, 42)
        top_layout.addWidget(self.brand_mark)
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        self.title_label = QLabel("FixSound")
        self.title_label.setObjectName("brandTitle")
        self.subtitle_label = QLabel()
        self.subtitle_label.setObjectName("brandSubtitle")
        title_box.addWidget(self.title_label)
        title_box.addWidget(self.subtitle_label)
        top_layout.addLayout(title_box)
        top_layout.addStretch(1)
        self.import_button = QPushButton()
        self.import_button.setObjectName("secondaryButton")
        self.import_button.clicked.connect(self._browse)
        self.export_button = QPushButton()
        self.export_button.setObjectName("primaryButton")
        self.export_button.clicked.connect(self._start_processing)
        self.theme_button = QPushButton()
        self.theme_button.setObjectName("ghostButton")
        self.theme_button.clicked.connect(self._toggle_theme)
        self.language_label = QLabel()
        self.language_label.setObjectName("toolbarCaption")
        self.language_combo = QComboBox()
        self.language_combo.addItem("English", "en")
        self.language_combo.addItem("\u0627\u0644\u0639\u0631\u0628\u064a\u0629", "ar")
        self.language_combo.currentIndexChanged.connect(self._language_changed)
        top_layout.addWidget(self.import_button)
        top_layout.addWidget(self.export_button)
        top_layout.addWidget(self.theme_button)
        top_layout.addWidget(self.language_label)
        top_layout.addWidget(self.language_combo)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_media_panel())
        splitter.addWidget(self._build_editor_panel())
        splitter.addWidget(self._build_inspector_panel())
        splitter.setSizes([245, 690, 360])
        root_layout.addWidget(topbar)
        root_layout.addWidget(splitter, 1)
        root_layout.addWidget(self._build_transport_panel())
        root_layout.addWidget(self._build_export_panel())

        self.log_label = QToolButton()
        self.log_label.setObjectName("logToggle")
        self.log_label.setCheckable(True)
        self.log_label.toggled.connect(lambda checked: self.log_edit.setVisible(checked))
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setMaximumHeight(105)
        self.log_edit.setVisible(False)
        root_layout.addWidget(self.log_label)
        root_layout.addWidget(self.log_edit)
        self.setCentralWidget(page)

    def _build_media_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 5, 0)
        self.media_group = QGroupBox()
        group_layout = QVBoxLayout(self.media_group)
        self.media_bin = MediaBinList()
        self.media_bin.currentRowChanged.connect(self._media_row_changed)
        group_layout.addWidget(self.media_bin, 1)
        buttons = QHBoxLayout()
        self.add_media_button = QPushButton()
        self.add_media_button.setObjectName("secondaryButton")
        self.add_media_button.clicked.connect(self._browse)
        self.remove_media_button = QPushButton()
        self.remove_media_button.setObjectName("ghostButton")
        self.remove_media_button.clicked.connect(self._remove_media)
        buttons.addWidget(self.add_media_button)
        buttons.addWidget(self.remove_media_button)
        group_layout.addLayout(buttons)
        layout.addWidget(self.media_group, 1)

        self.metadata_group = QGroupBox()
        metadata_layout = QVBoxLayout(self.metadata_group)
        self.metadata_label = QLabel()
        self.metadata_label.setObjectName("analysisLabel")
        self.metadata_label.setWordWrap(True)
        metadata_layout.addWidget(self.metadata_label)
        self.engine_status_label = QLabel()
        self.engine_status_label.setObjectName("engineStatus")
        self.engine_status_label.setWordWrap(True)
        metadata_layout.addWidget(self.engine_status_label)
        layout.addWidget(self.metadata_group)
        return panel

    def _build_editor_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(4, 0, 4, 0)
        self.editor_group = QGroupBox()
        editor_layout = QVBoxLayout(self.editor_group)
        waveform_row = QHBoxLayout()
        self.waveform = AudioWaveformWidget()
        self.waveform.selectionChanged.connect(self._waveform_selection_changed)
        self.waveform.seekRequested.connect(lambda value: self.media_player.setPosition(int(value * 1000)))
        waveform_row.addWidget(self.waveform, 1)
        self.peak_meter = PeakMeterWidget()
        waveform_row.addWidget(self.peak_meter)
        editor_layout.addLayout(waveform_row, 1)
        self.waveform_hint = QLabel()
        self.waveform_hint.setObjectName("sectionHint")
        self.waveform_hint.setWordWrap(True)
        editor_layout.addWidget(self.waveform_hint)
        metric_grid = QGridLayout()
        metric_grid.setSpacing(6)
        self.metric_lufs = MetricLabel("LUFS")
        self.metric_noise = MetricLabel("Noise floor")
        self.metric_peak = MetricLabel("True peak")
        self.metric_speech = MetricLabel("Speech activity")
        self.metric_hum = MetricLabel("Hum / clipping")
        for index, widget in enumerate((self.metric_lufs, self.metric_noise, self.metric_peak, self.metric_speech, self.metric_hum)):
            metric_grid.addWidget(widget, 0, index)
        editor_layout.addLayout(metric_grid)
        layout.addWidget(self.editor_group, 1)
        return panel

    def _build_inspector_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(5, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(0, 0, 6, 0)
        inner_layout.setSpacing(9)

        profile_group = QGroupBox()
        profile_layout = QVBoxLayout(profile_group)
        self.preset_combo = QComboBox()
        self.preset_combo.addItem("Auto Enhance", "auto")
        for profile in VOICEOVER_PROFILES:
            self.preset_combo.addItem(profile.name, profile.id)
        self.preset_combo.addItem("Speech clarity", "speech")
        self.preset_combo.currentIndexChanged.connect(self._profile_changed)
        profile_layout.addWidget(self.preset_combo)
        self.profile_description = QLabel()
        self.profile_description.setObjectName("mutedLabel")
        self.profile_description.setWordWrap(True)
        profile_layout.addWidget(self.profile_description)
        inner_layout.addWidget(profile_group)

        engine_group = QGroupBox()
        engine_layout = QGridLayout(engine_group)
        self.engine_label = QLabel()
        self.engine_label.setObjectName("fieldLabel")
        self.engine_combo = QComboBox()
        self.engine_combo.addItem("Smart / automatic", "auto")
        self.engine_combo.addItem("Professional DeepFilterNet", "deepfilter")
        self.engine_combo.addItem("Fast FFmpeg", "ffmpeg")
        engine_layout.addWidget(self.engine_label, 0, 0)
        engine_layout.addWidget(self.engine_combo, 0, 1)
        self.noise_spin = self._spin(0, 1, 0.05, 2)
        self.presence_spin = self._spin(0, 1, 0.05, 2)
        self.compressor_spin = self._spin(0, 1, 0.05, 2)
        self.deesser_spin = self._spin(0, 1, 0.05, 2)
        self.target_lufs_spin = self._spin(-24, -10, 0.5, 1)
        self.target_lufs_spin.setValue(-16)
        self.dry_wet_spin = self._spin(0, 1, 0.05, 2)
        self.dry_wet_spin.setValue(1)
        controls = (
            ("noise", self.noise_spin), ("presence", self.presence_spin),
            ("compressor", self.compressor_spin), ("deesser", self.deesser_spin),
            ("target", self.target_lufs_spin), ("dry_wet", self.dry_wet_spin),
        )
        self.control_labels = []
        for row, (key, widget) in enumerate(controls, start=1):
            label = QLabel()
            label.setObjectName("fieldLabel")
            self.control_labels.append((label, key))
            engine_layout.addWidget(label, row, 0)
            engine_layout.addWidget(widget, row, 1)
        inner_layout.addWidget(engine_group)

        options_group = QGroupBox()
        options_layout = QVBoxLayout(options_group)
        self.hum_check = QCheckBox()
        self.dynamic_check = QCheckBox()
        self.declip_check = QCheckBox()
        self.normalizer_check = QCheckBox()
        self.deesser_check = QCheckBox()
        self.loudnorm_check = QCheckBox()
        self.limiter_check = QCheckBox()
        for checkbox in (self.hum_check, self.dynamic_check, self.declip_check, self.normalizer_check, self.deesser_check, self.loudnorm_check, self.limiter_check):
            options_layout.addWidget(checkbox)
        inner_layout.addWidget(options_group)
        inner_layout.addStretch(1)
        scroll.setWidget(inner)
        layout.addWidget(scroll, 1)
        return panel

    def _build_transport_panel(self) -> QWidget:
        group = QGroupBox()
        layout = QHBoxLayout(group)
        self.preview_original_button = QPushButton()
        self.preview_original_button.setObjectName("ghostButton")
        self.preview_original_button.clicked.connect(lambda: self._start_preview("original"))
        self.preview_render_button = QPushButton()
        self.preview_render_button.setObjectName("secondaryButton")
        self.preview_render_button.clicked.connect(lambda: self._start_preview("enhanced"))
        self.preview_play_button = QPushButton()
        self.preview_play_button.setObjectName("ghostButton")
        self.preview_play_button.clicked.connect(self._toggle_preview)
        self.preview_stop_button = QPushButton()
        self.preview_stop_button.setObjectName("ghostButton")
        self.preview_stop_button.clicked.connect(self._stop_preview)
        self.preview_compare_button = QPushButton()
        self.preview_compare_button.setObjectName("ghostButton")
        self.preview_compare_button.clicked.connect(self._compare_previews)
        for widget in (self.preview_original_button, self.preview_render_button, self.preview_play_button, self.preview_stop_button, self.preview_compare_button):
            layout.addWidget(widget)
        layout.addStretch(1)
        self.preview_start_label = QLabel()
        self.preview_start_label.setObjectName("fieldLabel")
        self.preview_start_spin = self._spin(0, 86400, 0.5, 1)
        self.preview_duration_label = QLabel()
        self.preview_duration_label.setObjectName("fieldLabel")
        self.preview_duration_spin = self._spin(1, 60, 0.5, 1)
        self.preview_duration_spin.setValue(8)
        self.preview_start_spin.valueChanged.connect(self._sync_preview_bounds)
        self.preview_duration_spin.valueChanged.connect(self._sync_preview_bounds)
        layout.addWidget(self.preview_start_label)
        layout.addWidget(self.preview_start_spin)
        layout.addWidget(self.preview_duration_label)
        layout.addWidget(self.preview_duration_spin)
        self.preview_slider = QSlider(Qt.Horizontal)
        self.preview_slider.setRange(0, 0)
        self.preview_slider.sliderMoved.connect(self.media_player.setPosition)
        layout.addWidget(self.preview_slider, 1)
        return group

    def _build_export_panel(self) -> QWidget:
        group = QGroupBox()
        layout = QGridLayout(group)
        self.output_kind_label = QLabel()
        self.output_kind_label.setObjectName("fieldLabel")
        self.output_kind_combo = QComboBox()
        self.output_kind_combo.currentIndexChanged.connect(self._output_kind_changed)
        self.format_label = QLabel()
        self.format_label.setObjectName("fieldLabel")
        self.format_combo = QComboBox()
        self.format_combo.currentIndexChanged.connect(self._refresh_output_path)
        self.path_label = QLabel()
        self.path_label.setObjectName("fieldLabel")
        self.output_path_edit = QLineEdit()
        self.output_path_edit.setReadOnly(True)
        self.output_browse_button = QPushButton()
        self.output_browse_button.setObjectName("ghostButton")
        self.output_browse_button.clicked.connect(self._browse_output)
        self.process_button = QPushButton()
        self.process_button.setObjectName("primaryButton")
        self.process_button.clicked.connect(self._start_processing)
        self.cancel_button = QPushButton()
        self.cancel_button.setObjectName("cancelButton")
        self.cancel_button.clicked.connect(self._cancel_processing)
        self.cancel_button.setEnabled(False)
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.status_label = QLabel()
        self.status_label.setObjectName("mutedLabel")
        layout.addWidget(self.output_kind_label, 0, 0)
        layout.addWidget(self.output_kind_combo, 0, 1)
        layout.addWidget(self.format_label, 0, 2)
        layout.addWidget(self.format_combo, 0, 3)
        layout.addWidget(self.path_label, 1, 0)
        layout.addWidget(self.output_path_edit, 1, 1, 1, 2)
        layout.addWidget(self.output_browse_button, 1, 3)
        layout.addWidget(self.progress_bar, 2, 0, 1, 2)
        layout.addWidget(self.status_label, 2, 2)
        layout.addWidget(self.cancel_button, 2, 3)
        return group

    @staticmethod
    def _spin(minimum: float, maximum: float, step: float, decimals: int) -> QDoubleSpinBox:
        widget = QDoubleSpinBox()
        widget.setRange(minimum, maximum)
        widget.setSingleStep(step)
        widget.setDecimals(decimals)
        return widget

    def _restore_settings(self) -> None:
        language_index = self.language_combo.findData(self.language_code)
        self.language_combo.setCurrentIndex(language_index if language_index >= 0 else 1)
        theme = self.settings_store.value("theme", "dark")
        self.theme_code = "light" if theme == "light" else "dark"
        profile = str(self.settings_store.value("profile", "natural"))
        index = self.preset_combo.findData(profile)
        self.preset_combo.setCurrentIndex(index if index >= 0 else 1)

    def _apply_theme(self) -> None:
        self.setStyleSheet(LIGHT_STYLESHEET if self.theme_code == "light" else DARK_STYLESHEET)
        self.theme_button.setText(self._t("theme") if hasattr(self, "theme_button") else "")
        self.settings_store.setValue("theme", self.theme_code)

    def _toggle_theme(self) -> None:
        self.theme_code = "light" if self.theme_code == "dark" else "dark"
        self._apply_theme()

    def _t(self, key: str) -> str:
        return TEXT.get(self.language_code, TEXT["en"]).get(key, TEXT["en"].get(key, key))

    def retranslate_ui(self) -> None:
        self.setWindowTitle("FixSound Studio")
        self.subtitle_label.setText(self._t("subtitle"))
        self.import_button.setText(self._t("import"))
        self.export_button.setText(self._t("export"))
        self.language_label.setText(self._t("language"))
        self.theme_button.setText(self._t("theme"))
        self.media_group.setTitle(self._t("media_bin"))
        self.add_media_button.setText(self._t("add_media"))
        self.remove_media_button.setText(self._t("remove"))
        self.metadata_group.setTitle(self._t("metadata"))
        self.editor_group.setTitle(self._t("editor"))
        self.waveform_hint.setText(self._t("wave_hint"))
        self.engine_label.setText(self._t("engine"))
        self.profile_description.setText(self._profile_description())
        for label, key in self.control_labels:
            label.setText(self._t(key))
        option_widgets = (
            (self.hum_check, "hum"), (self.dynamic_check, "dynamic"), (self.declip_check, "declip"),
            (self.normalizer_check, "normalizer"), (self.deesser_check, "deesser"),
            (self.loudnorm_check, "loudnorm"), (self.limiter_check, "limiter"),
        )
        for widget, key in option_widgets:
            widget.setText(self._t(key))
        self.preview_original_button.setText(self._t("original"))
        self.preview_render_button.setText(self._t("enhanced"))
        self.preview_play_button.setText(self._t("play"))
        self.preview_stop_button.setText(self._t("stop"))
        self.preview_compare_button.setText(self._t("compare"))
        self.preview_start_label.setText(self._t("start"))
        self.preview_duration_label.setText(self._t("duration"))
        self.output_kind_label.setText(self._t("output_kind"))
        self.format_label.setText(self._t("format"))
        self.path_label.setText(self._t("path"))
        self.output_browse_button.setText(self._t("browse"))
        self.process_button.setText(self._t("improve"))
        self.cancel_button.setText(self._t("cancel"))
        self.log_label.setText(self._t("log"))
        for index, data in enumerate(("auto", "natural", "broadcast", "interview", "repair", "speech")):
            self.preset_combo.setItemText(index, self._profile_name(data))
        self.engine_combo.setItemText(0, self._t("engine_auto"))
        self.engine_combo.setItemText(1, self._t("engine_pro"))
        self.engine_combo.setItemText(2, self._t("engine_fast"))
        self._refresh_output_options()
        self._refresh_output_path()
        self._update_metadata_label()
        self._update_analysis_label()
        self._refresh_engine_status()

    def _profile_name(self, profile_id: str) -> str:
        if profile_id == "auto":
            return self._t("auto")
        if profile_id == "speech":
            return self._t("speech")
        key = profile_id if profile_id in {"natural", "broadcast", "interview", "repair"} else "natural"
        return self._t(key)

    def _profile_description(self) -> str:
        data = self.preset_combo.currentData()
        if data == "auto":
            return self._t("subtitle")
        if data == "speech":
            return get_preset("speech").description
        return get_voiceover_profile(str(data)).description

    def _language_changed(self, _index: int) -> None:
        self.language_code = str(self.language_combo.currentData() or "en")
        self.settings_store.setValue("language", self.language_code)
        self.setLayoutDirection(Qt.RightToLeft if self.language_code == "ar" else Qt.LeftToRight)
        self.retranslate_ui()

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, self._t("import"), "", "Media (*.wav *.mp3 *.flac *.m4a *.aac *.mp4 *.mkv *.mov *.avi *.webm);;All files (*)")
        if path:
            self._select_file(Path(path))

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls() and any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self._select_file(Path(url.toLocalFile()))
                event.acceptProposedAction()
                return

    def _select_file(self, path: Path) -> None:
        self._stop_preview(delete=True)
        self._stop_analysis()
        try:
            asset = inspect_media(path)
        except MediaError as exc:
            QMessageBox.warning(self, self._t("error"), str(exc))
            return
        self.selected_path = path
        self.selected_asset = asset
        self.selected_info = asset.info
        self.audio_analysis = None
        self.media_bin.clear()
        self.media_bin.add_asset(path.name, asset.kind.upper(), asset.info.duration_text)
        self.media_bin.setCurrentRow(0)
        self.waveform.set_original(None)
        self.waveform.set_enhanced(None)
        self.status_label.setText(self._t("analyzing"))
        self.process_button.setEnabled(False)
        self.export_button.setEnabled(False)
        self.preview_original_button.setEnabled(False)
        self.preview_render_button.setEnabled(False)
        self._update_metadata_label()
        self._refresh_output_options()
        self._refresh_output_path()
        self._append_log(f"Imported: {path}")
        self._start_analysis()

    def _media_row_changed(self, row: int) -> None:
        if row != 0 or not self.selected_path:
            return
        self._update_metadata_label()

    def _remove_media(self) -> None:
        if not self.selected_path:
            return
        self._stop_preview(delete=True)
        self._stop_analysis()
        self.selected_path = None
        self.selected_asset = None
        self.selected_info = None
        self.audio_analysis = None
        self.media_bin.clear()
        self.waveform.set_original(None)
        self.waveform.set_enhanced(None)
        self.process_button.setEnabled(False)
        self.export_button.setEnabled(False)
        self._update_metadata_label()
        self._refresh_output_options()
        self._refresh_output_path()

    def _start_analysis(self) -> None:
        if not self.selected_path:
            return
        self._stop_analysis()
        self.analysis_cancel_event = threading.Event()
        self.analysis_thread = QThread(self)
        self.analysis_worker = AnalysisWorker(self.selected_path, self.analysis_cancel_event)
        self.analysis_worker.moveToThread(self.analysis_thread)
        self.analysis_thread.started.connect(self.analysis_worker.run)
        self.analysis_worker.finished.connect(self._analysis_finished)
        self.analysis_worker.failed.connect(self._analysis_failed)
        self.analysis_worker.finished.connect(self.analysis_thread.quit)
        self.analysis_worker.failed.connect(self.analysis_thread.quit)
        self.analysis_worker.finished.connect(self.analysis_worker.deleteLater)
        self.analysis_worker.failed.connect(self.analysis_worker.deleteLater)
        self.analysis_thread.finished.connect(self._analysis_thread_finished)
        self.analysis_thread.start()

    @Slot(object)
    def _analysis_finished(self, analysis: AudioAnalysis) -> None:
        self.audio_analysis = analysis
        self.waveform.set_original(analysis.waveform)
        self.process_button.setEnabled(True)
        self.export_button.setEnabled(True)
        self.preview_original_button.setEnabled(True)
        self.preview_render_button.setEnabled(True)
        self.status_label.setText(self._t("ready"))
        self._update_analysis_label()
        self._append_log("Audio diagnosis completed.")

    def _analysis_failed(self, detail: str) -> None:
        self.status_label.setText(detail)
        self._append_log(detail)
        self.process_button.setEnabled(bool(self.selected_info))
        self.export_button.setEnabled(bool(self.selected_info))

    def _stop_analysis(self) -> None:
        if self.analysis_cancel_event:
            self.analysis_cancel_event.set()

    def _analysis_thread_finished(self) -> None:
        if self.analysis_thread:
            self.analysis_thread.deleteLater()
        self.analysis_thread = None
        self.analysis_worker = None
        self.analysis_cancel_event = None

    def _update_metadata_label(self) -> None:
        if not self.selected_info:
            self.metadata_label.setText(self._t("no_media"))
            return
        info = self.selected_info
        size = f"{info.width} x {info.height}" if info.width and info.height else "audio"
        kind = self.selected_asset.kind.upper() if self.selected_asset else ("VIDEO" if info.has_video else "AUDIO")
        self.metadata_label.setText(f"{self.selected_path.name}\\n{kind} | {size}\\n{info.duration_text} | {info.audio_codec or "audio"} | {info.sample_rate or "?"} Hz")

    def _update_analysis_label(self) -> None:
        if not self.audio_analysis:
            self.analysis_label_text = self._t("analysis_pending") if self.selected_info else self._t("no_media")
            return
        analysis = self.audio_analysis
        lufs = f"{analysis.integrated_lufs:.1f}" if analysis.integrated_lufs is not None else "-"
        noise = f"{analysis.noise_floor_dbfs:.1f}" if analysis.noise_floor_dbfs is not None else "-"
        peak = f"{analysis.true_peak_dbfs:.1f}" if analysis.true_peak_dbfs is not None else "-"
        self.metric_lufs.setText(f"LUFS\\n{lufs}")
        self.metric_noise.setText(f"Noise floor\\n{noise} dBFS")
        self.metric_peak.setText(f"True peak\\n{peak} dBFS")
        self.metric_speech.setText(f"Speech activity\\n{analysis.speech_activity * 100:.0f}%")
        hum = f"{analysis.hum_frequency} Hz" if analysis.hum_frequency else self._t("no")
        clipping = self._t("yes") if analysis.clipping else self._t("no")
        self.metric_hum.setText(f"Hum / clipping\\n{hum} | {clipping}")
        self.peak_meter.set_level(analysis.true_peak_dbfs)

    def _refresh_engine_status(self) -> None:
        status = DeepFilterEngine().diagnostics()
        self.engine_status_label.setText((self._t("engine_ready") if status.available else self._t("engine_missing")) + (f"  {status.version}" if status.available else ""))
        self.engine_status_label.setProperty("available", status.available)
        self.engine_status_label.style().unpolish(self.engine_status_label)
        self.engine_status_label.style().polish(self.engine_status_label)

    def _refresh_output_options(self) -> None:
        current_kind = self.output_kind_combo.currentData()
        self.output_kind_combo.blockSignals(True)
        self.output_kind_combo.clear()
        self.output_kind_combo.addItem(self._t("audio_only"), "audio")
        if self.selected_info and self.selected_info.has_video:
            self.output_kind_combo.addItem(self._t("video"), "video")
        index = self.output_kind_combo.findData(current_kind)
        if index < 0:
            index = 1 if self.selected_info and self.selected_info.has_video else 0
        self.output_kind_combo.setCurrentIndex(index)
        self.output_kind_combo.blockSignals(False)
        self._output_kind_changed()

    def _output_kind_changed(self, _index: int = 0) -> None:
        is_video = self.output_kind_combo.currentData() == "video"
        self.format_combo.blockSignals(True)
        self.format_combo.clear()
        if is_video:
            self.format_combo.addItem(self._t("mp4"), "wav")
        else:
            self.format_combo.addItem(self._t("wav"), "wav")
            self.format_combo.addItem(self._t("mp3"), "mp3")
        self.format_combo.blockSignals(False)
        self._refresh_output_path()

    def _refresh_output_path(self, _index: int = 0) -> None:
        if not self.selected_path:
            self.output_path_edit.clear()
            return
        if self.output_kind_combo.currentData() == "video":
            output = output_path_for(self.selected_path)
        else:
            output = default_audio_output_path(self.selected_path, str(self.format_combo.currentData() or "wav"))
        self.output_path_edit.setText(str(output))

    def _browse_output(self) -> None:
        if not self.selected_path:
            return
        kind = self.output_kind_combo.currentData()
        if kind == "video":
            selected, _ = QFileDialog.getSaveFileName(self, self._t("output"), str(output_path_for(self.selected_path)), "MP4 (*.mp4)")
        else:
            fmt = str(self.format_combo.currentData() or "wav")
            selected, _ = QFileDialog.getSaveFileName(self, self._t("output"), str(default_audio_output_path(self.selected_path, fmt)), f"{fmt.upper()} (*.{fmt})")
        if selected:
            self.output_path_edit.setText(selected)

    def _profile_changed(self, _index: int) -> None:
        data = str(self.preset_combo.currentData() or "natural")
        if data == "auto":
            settings = get_voiceover_profile("natural").settings
        elif data == "speech":
            settings = get_preset("speech").settings
        else:
            settings = get_voiceover_profile(data).settings
        self._set_controls(settings)
        self.profile_description.setText(self._profile_description())
        self.settings_store.setValue("profile", data)

    def _set_controls(self, settings: AudioSettings) -> None:
        for widget, value in (
            (self.noise_spin, settings.effective_noise_strength),
            (self.presence_spin, settings.speech_focus),
            (self.compressor_spin, settings.compressor_amount),
            (self.deesser_spin, settings.deesser_strength),
            (self.target_lufs_spin, settings.target_lufs),
            (self.dry_wet_spin, settings.dry_wet),
        ):
            widget.blockSignals(True)
            widget.setValue(value)
            widget.blockSignals(False)
        engine_index = self.engine_combo.findData(settings.engine)
        self.engine_combo.blockSignals(True)
        self.engine_combo.setCurrentIndex(engine_index if engine_index >= 0 else 0)
        self.engine_combo.blockSignals(False)
        for widget, value in (
            (self.hum_check, settings.hum_removal),
            (self.dynamic_check, settings.dynamic_eq),
            (self.declip_check, settings.declip),
            (self.normalizer_check, settings.speech_normalizer),
            (self.deesser_check, settings.deesser),
            (self.loudnorm_check, settings.loudnorm),
            (self.limiter_check, settings.limiter),
        ):
            widget.blockSignals(True)
            widget.setChecked(value)
            widget.blockSignals(False)

    def _settings_from_controls(self) -> AudioSettings:
        profile = str(self.preset_combo.currentData() or "custom")
        if profile == "auto":
            profile = "natural"
        if profile == "speech":
            profile = "custom"
        return AudioSettings(
            engine=str(self.engine_combo.currentData() or "auto"),
            voiceover_profile=profile,
            noise_strength=self.noise_spin.value(),
            speech_focus=self.presence_spin.value(),
            dialogue_enhance=self.presence_spin.value() * 0.8,
            compressor=True,
            compressor_amount=self.compressor_spin.value(),
            deesser=self.deesser_check.isChecked(),
            deesser_strength=self.deesser_spin.value(),
            hum_removal=self.hum_check.isChecked(),
            dynamic_eq=self.dynamic_check.isChecked(),
            declip=self.declip_check.isChecked(),
            speech_normalizer=self.normalizer_check.isChecked(),
            loudnorm=self.loudnorm_check.isChecked(),
            limiter=self.limiter_check.isChecked(),
            target_lufs=self.target_lufs_spin.value(),
            dry_wet=self.dry_wet_spin.value(),
        )

    def _settings_for_job(self) -> AudioSettings:
        settings = self._settings_from_controls()
        settings.validate()
        return settings

    def _sync_preview_bounds(self, _value: float = 0.0) -> None:
        if not self.selected_info:
            return
        duration = max(0.0, self.selected_info.duration)
        self.preview_start_spin.setMaximum(duration)
        available = max(1.0, min(60.0, duration - self.preview_start_spin.value()))
        self.preview_duration_spin.setMaximum(available)
        if self.preview_duration_spin.value() > available:
            self.preview_duration_spin.setValue(available)
        self.waveform.set_selection(self.preview_start_spin.value(), self.preview_duration_spin.value())

    def _waveform_selection_changed(self, start: float, duration: float) -> None:
        self.preview_start_spin.blockSignals(True)
        self.preview_duration_spin.blockSignals(True)
        self.preview_start_spin.setValue(start)
        self.preview_duration_spin.setValue(duration)
        self.preview_start_spin.blockSignals(False)
        self.preview_duration_spin.blockSignals(False)
        self._stop_preview(delete=True)
        self._sync_preview_bounds()

    def _start_preview(self, kind: str) -> None:
        if not self.selected_path or not self.selected_info:
            QMessageBox.information(self, self._t("error"), self._t("choose_file"))
            return
        if self.preview_thread and self.preview_thread.isRunning():
            return
        try:
            settings = self._settings_for_job()
        except ValueError as exc:
            QMessageBox.warning(self, self._t("error"), str(exc))
            return
        self._delete_preview(kind)
        request = PreviewRequest(self.selected_path, self.preview_start_spin.value(), self.preview_duration_spin.value(), settings, kind)
        self.preview_cancel_event = threading.Event()
        self.preview_thread = QThread(self)
        self.preview_worker = PreviewWorker(request, self.preview_cancel_event)
        self.preview_worker.moveToThread(self.preview_thread)
        self.preview_thread.started.connect(self.preview_worker.run)
        self.preview_worker.finished.connect(self._preview_finished)
        self.preview_worker.failed.connect(self._preview_failed)
        self.preview_worker.finished.connect(self.preview_thread.quit)
        self.preview_worker.failed.connect(self.preview_thread.quit)
        self.preview_worker.finished.connect(self.preview_worker.deleteLater)
        self.preview_worker.failed.connect(self.preview_worker.deleteLater)
        self.preview_thread.finished.connect(self._preview_thread_finished)
        self.preview_original_button.setEnabled(False)
        self.preview_render_button.setEnabled(False)
        self.preview_play_button.setEnabled(False)
        self.preview_compare_button.setEnabled(False)
        self.status_label.setText(self._t("previewing"))
        self.preview_thread.start()

    def _preview_finished(self, path: str, kind: str) -> None:
        path = Path(path)
        if kind == "original":
            self.original_preview_path = path
        else:
            self.enhanced_preview_path = path
            try:
                self.waveform.set_enhanced(cached_waveform(path, points=600), self.preview_start_spin.value())
            except Exception:
                self.waveform.set_enhanced(None)
        self.current_preview_kind = kind
        self.media_player.setSource(QUrl.fromLocalFile(str(path)))
        self.media_player.play()
        self.preview_play_button.setEnabled(True)
        self.preview_stop_button.setEnabled(True)
        self.preview_compare_button.setEnabled(bool(self.original_preview_path and self.enhanced_preview_path))
        self.status_label.setText(self._t("preview_ready"))

    def _preview_failed(self, detail: str, _kind: str) -> None:
        self.status_label.setText(detail)
        self._append_log(detail)

    def _preview_thread_finished(self) -> None:
        if self.preview_thread:
            self.preview_thread.deleteLater()
        self.preview_thread = None
        self.preview_worker = None
        self.preview_cancel_event = None

    def _toggle_preview(self) -> None:
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
        else:
            self.media_player.play()

    def _compare_previews(self) -> None:
        target = self.original_preview_path if self.current_preview_kind == "enhanced" else self.enhanced_preview_path
        if not target:
            return
        self.current_preview_kind = "original" if self.current_preview_kind == "enhanced" else "enhanced"
        self.media_player.setSource(QUrl.fromLocalFile(str(target)))
        self.media_player.play()

    def _delete_preview(self, kind: str) -> None:
        path = self.original_preview_path if kind == "original" else self.enhanced_preview_path
        remove_preview(path)
        if kind == "original":
            self.original_preview_path = None
        else:
            self.enhanced_preview_path = None
            self.waveform.set_enhanced(None)

    def _stop_preview(self, delete: bool = False) -> None:
        if self.preview_cancel_event:
            self.preview_cancel_event.set()
        self.media_player.stop()
        self.preview_slider.setValue(0)
        if delete:
            self._delete_preview("original")
            self._delete_preview("enhanced")
            self.preview_play_button.setEnabled(False)
            self.preview_stop_button.setEnabled(False)
            self.preview_compare_button.setEnabled(False)
            self.media_player.setSource(QUrl())

    def _preview_position_changed(self, position: int) -> None:
        if not self.preview_slider.isSliderDown():
            self.preview_slider.setValue(position)
        if self.preview_duration_spin.value():
            self.waveform.set_playhead(self.preview_start_spin.value() + position / 1000.0)

    def _preview_duration_changed(self, duration: int) -> None:
        self.preview_slider.setRange(0, max(0, duration))

    def _update_meter(self, position: int) -> None:
        if not self.audio_analysis or not self.audio_analysis.waveform.values:
            return
        fraction = max(0.0, min(1.0, position / max(1, self.media_player.duration())))
        index = min(len(self.audio_analysis.waveform.values) - 1, int(fraction * len(self.audio_analysis.waveform.values)))
        value = self.audio_analysis.waveform.values[index]
        self.peak_meter.set_level(20 * __import__("math").log10(max(value, 1e-4)))

    def _start_processing(self) -> None:
        if not self.selected_path or not self.selected_info:
            QMessageBox.information(self, self._t("error"), self._t("choose_file"))
            return
        try:
            settings = self._settings_for_job()
        except ValueError as exc:
            QMessageBox.warning(self, self._t("error"), str(exc))
            return
        output_kind = str(self.output_kind_combo.currentData() or "audio")
        audio_format = str(self.format_combo.currentData() or "wav")
        output_path = Path(self.output_path_edit.text())
        request = AudioExportRequest(self.selected_path, output_kind, audio_format, output_path, settings)
        try:
            request.validate()
        except MediaError as exc:
            QMessageBox.warning(self, self._t("error"), str(exc))
            return
        self.processing_cancel_event = threading.Event()
        self.processing_thread = QThread(self)
        self.processing_worker = ProcessingWorker(request, self.processing_cancel_event)
        self.processing_worker.moveToThread(self.processing_thread)
        self.processing_thread.started.connect(self.processing_worker.run)
        self.processing_worker.progress.connect(self.progress_bar.setValue)
        self.processing_worker.message.connect(self._append_log)
        self.processing_worker.finished.connect(self._processing_finished)
        self.processing_worker.failed.connect(self._processing_failed)
        self.processing_worker.finished.connect(self.processing_thread.quit)
        self.processing_worker.failed.connect(self.processing_thread.quit)
        self.processing_worker.finished.connect(self.processing_worker.deleteLater)
        self.processing_worker.failed.connect(self.processing_worker.deleteLater)
        self.processing_thread.finished.connect(self._processing_thread_finished)
        self.process_button.setEnabled(False)
        self.export_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.status_label.setText(self._t("analyzing"))
        self.progress_bar.setValue(0)
        self.processing_thread.start()

    def _cancel_processing(self) -> None:
        if self.processing_cancel_event:
            self.processing_cancel_event.set()
            self.cancel_button.setEnabled(False)
            self.status_label.setText(self._t("cancelled"))

    def _processing_finished(self, result) -> None:
        self.progress_bar.setValue(100)
        self.status_label.setText(f"{self._t('success')}: {result.output_path}")
        self._append_log(f"Created: {result.output_path}")
        self.process_button.setEnabled(True)
        self.export_button.setEnabled(True)

    def _processing_failed(self, detail: str, cancelled: bool) -> None:
        self.status_label.setText(self._t("cancelled") if cancelled else detail)
        self._append_log(detail)
        if not cancelled:
            QMessageBox.critical(self, self._t("error"), detail)
        self.process_button.setEnabled(bool(self.audio_analysis))
        self.export_button.setEnabled(bool(self.audio_analysis))

    def _processing_thread_finished(self) -> None:
        if self.processing_thread:
            self.processing_thread.deleteLater()
        self.processing_thread = None
        self.processing_worker = None
        self.processing_cancel_event = None
        self.cancel_button.setEnabled(False)

    def _append_log(self, text: str) -> None:
        self.log_edit.append(text)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.processing_thread and self.processing_thread.isRunning():
            self._cancel_processing()
            event.ignore()
            return
        self._stop_preview(delete=True)
        self._stop_analysis()
        self.settings_store.setValue("language", self.language_code)
        event.accept()
