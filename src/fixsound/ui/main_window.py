from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QSettings, QThread, Qt, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QScrollArea,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSlider,
    QSpinBox,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core.ffmpeg import DependencyError
from ..core.models import AudioSettings, MediaInfo
from ..core.presets import PRESETS, get_preset
from ..core.preview import PreviewError, remove_preview, render_audio_preview
from ..core.processor import ProcessingCancelled, ProcessingError, ProcessingResult, VideoProcessor, media_info, output_path_for
from .styles import APP_STYLESHEET


TEXT = {
    "en": {
        "title": "FixSound", "subtitle": "Fast local audio cleanup for your videos", "language": "Language",
        "file": "Video file", "browse": "Browse…", "drop": "Drop a video here or choose Browse",
        "supported": "The original file is never overwritten.", "preset": "Preset", "advanced": "Advanced audio settings",
        "custom": "Use advanced custom settings", "denoise": "Noise reduction (dB)", "hum": "Remove electrical hum",
        "highpass": "High-pass (Hz)", "lowpass": "Low-pass (Hz)", "eq": "Speech EQ gain (dB)",
        "compressor": "Dynamic compressor", "loudnorm": "Loudness normalization", "deesser": "Reduce sibilance",
        "volume": "Volume multiplier", "output": "Output", "output_hint": "A new MP4 file will be created beside the source.",
        "improve": "Improve audio", "cancel": "Cancel", "ready": "Ready", "choose_file": "Choose a video file first.",
        "analyzing": "Analyzing media…", "video_info": "Video: {size} • {duration} • Audio: {audio} {rate} Hz",
        "no_info": "No media selected", "success": "Finished: {path}", "cancelled": "Processing cancelled.",
        "error": "Error", "select_title": "Select video", "select_filter": "Video files (*.mp4 *.mkv *.mov *.avi *.webm);;All files (*)",
        "invalid": "Please correct the advanced settings before processing.",
        "missing_engine": "FFmpeg is not available. Put ffmpeg.exe and ffprobe.exe in the bundled vendor\\ffmpeg folder.",
        "log": "Activity log",
    },
    "ar": {
        "title": "FixSound", "subtitle": "تحسين صوت الفيديو بسرعة وبشكل محلي", "language": "اللغة", "file": "ملف الفيديو",
        "browse": "اختيار…", "drop": "أسقط الفيديو هنا أو اضغط اختيار", "supported": "لن يتم استبدال الملف الأصلي.",
        "preset": "النمط الجاهز", "advanced": "إعدادات الصوت المتقدمة", "custom": "استخدام الإعدادات المتقدمة المخصصة",
        "denoise": "إزالة الضجيج (ديسيبل)", "hum": "إزالة الطنين الكهربائي", "highpass": "مرشح الترددات المنخفضة (هرتز)",
        "lowpass": "مرشح الترددات العالية (هرتز)", "eq": "رفع وضوح الكلام (ديسيبل)", "compressor": "ضغط النطاق الديناميكي",
        "loudnorm": "توحيد مستوى الصوت", "deesser": "تقليل أصوات السين والشين", "volume": "مضاعف مستوى الصوت",
        "output": "الإخراج", "output_hint": "سيتم إنشاء ملف MP4 جديد بجانب الملف الأصلي.", "improve": "تحسين الصوت",
        "cancel": "إلغاء", "ready": "جاهز", "choose_file": "اختر ملف فيديو أولًا.", "analyzing": "جارٍ تحليل الملف…",
        "video_info": "الفيديو: {size} • المدة: {duration} • الصوت: {audio} بتردد {rate} هرتز", "no_info": "لم يتم اختيار ملف",
        "success": "اكتملت المعالجة: {path}", "cancelled": "تم إلغاء المعالجة.", "error": "خطأ", "select_title": "اختيار فيديو",
        "select_filter": "ملفات الفيديو (*.mp4 *.mkv *.mov *.avi *.webm);;كل الملفات (*)", "invalid": "صحح الإعدادات المتقدمة قبل بدء المعالجة.",
        "missing_engine": "FFmpeg غير متوفر. ضع ffmpeg.exe وffprobe.exe داخل مجلد vendor\\ffmpeg المضمّن.", "log": "سجل النشاط",
    },
}


TEXT["en"].update({
    "preview": "Audio preview",
    "preview_start": "Start (seconds)",
    "preview_duration": "Duration (seconds)",
    "render_preview": "Render preview",
    "play_pause": "Play / Pause",
    "stop": "Stop",
    "previewing": "Rendering preview...",
    "preview_ready": "Preview ready",
    "preview_error": "Preview error",
})
TEXT["ar"].update({
    "preview": "\u0627\u0644\u0645\u0639\u0627\u064a\u0646\u0629 \u0627\u0644\u0635\u0648\u062a\u064a\u0629",
    "preview_start": "\u0627\u0644\u0628\u062f\u0627\u064a\u0629 (\u062b\u0648\u0627\u0646\u064d)",
    "preview_duration": "\u0627\u0644\u0645\u062f\u0629 (\u062b\u0648\u0627\u0646\u064d)",
    "render_preview": "\u0625\u0646\u0634\u0627\u0621 \u0645\u0639\u0627\u064a\u0646\u0629",
    "play_pause": "\u062a\u0634\u063a\u064a\u0644 / \u0625\u064a\u0642\u0627\u0641",
    "stop": "\u0625\u064a\u0642\u0627\u0641",
    "previewing": "\u062c\u0627\u0631\u064d \u0625\u0646\u0634\u0627\u0621 \u0627\u0644\u0645\u0639\u0627\u064a\u0646\u0629...",
    "preview_ready": "\u0627\u0644\u0645\u0639\u0627\u064a\u0646\u0629 \u062c\u0627\u0647\u0632\u0629",
    "preview_error": "\u062e\u0637\u0623 \u0641\u064a \u0627\u0644\u0645\u0639\u0627\u064a\u0646\u0629",
})
class ProcessingWorker(QObject):
    progress = Signal(int)
    message = Signal(str)
    finished = Signal(object)
    failed = Signal(str, bool)

    def __init__(self, input_path: Path, settings: AudioSettings, cancel_event: threading.Event) -> None:
        super().__init__()
        self.input_path = input_path
        self.settings = settings
        self.cancel_event = cancel_event
        self.processor = VideoProcessor()

    @Slot()
    def run(self) -> None:
        try:
            result = self.processor.process(
                self.input_path,
                self.settings,
                progress=lambda value: self.progress.emit(int(value * 100)),
                message=self.message.emit,
                cancel_event=self.cancel_event,
            )
            self.finished.emit(result)
        except ProcessingCancelled as exc:
            self.failed.emit(str(exc), True)
        except Exception as exc:
            self.failed.emit(str(exc), False)


class PreviewWorker(QObject):
    finished = Signal(str)
    failed = Signal(str)

    def __init__(self, input_path: Path, settings: AudioSettings, start_seconds: float, duration_seconds: float) -> None:
        super().__init__()
        self.input_path = input_path
        self.settings = settings
        self.start_seconds = start_seconds
        self.duration_seconds = duration_seconds

    @Slot()
    def run(self) -> None:
        try:
            output = render_audio_preview(
                self.input_path,
                self.settings,
                self.start_seconds,
                self.duration_seconds,
            )
            self.finished.emit(str(output))
        except Exception as exc:
            self.failed.emit(str(exc))

class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.settings_store = QSettings("MohammedBoure", "FixSound")
        self.language_code = str(self.settings_store.value("language", "ar"))
        self.selected_path: Path | None = None
        self.selected_info: MediaInfo | None = None
        self.thread: QThread | None = None
        self.worker: ProcessingWorker | None = None
        self.cancel_event: threading.Event | None = None
        self.preview_thread: QThread | None = None
        self.preview_worker: PreviewWorker | None = None
        self.preview_path: Path | None = None
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(1.0)
        self.media_player = QMediaPlayer(self)
        self.media_player.setAudioOutput(self.audio_output)
        self._close_after_preview = False
        self._build_ui()
        self._restore_settings()
        self.retranslate_ui()
        self.setAcceptDrops(True)
        self.media_player.positionChanged.connect(self._preview_position_changed)
        self.media_player.durationChanged.connect(self._preview_duration_changed)
        self.media_player.playbackStateChanged.connect(lambda _state: None)
        self.setStyleSheet(APP_STYLESHEET)

    def _build_ui(self) -> None:
        self.setMinimumSize(760, 700)
        self.resize(960, 820)

        header = QFrame()
        header.setObjectName("headerCard")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 16, 20, 16)
        header_layout.setSpacing(14)
        self.brand_mark = QLabel("FS")
        self.brand_mark.setObjectName("brandMark")
        self.brand_mark.setAlignment(Qt.AlignCenter)
        self.brand_mark.setFixedSize(52, 52)
        header_layout.addWidget(self.brand_mark)

        title_layout = QVBoxLayout()
        title_layout.setSpacing(2)
        self.title_label = QLabel()
        self.title_label.setObjectName("brandTitle")
        self.subtitle_label = QLabel()
        self.subtitle_label.setObjectName("brandSubtitle")
        title_layout.addWidget(self.title_label)
        title_layout.addWidget(self.subtitle_label)
        header_layout.addLayout(title_layout)
        header_layout.addStretch(1)

        language_layout = QVBoxLayout()
        language_layout.setSpacing(3)
        self.language_label = QLabel()
        self.language_label.setObjectName("headerCaption")
        self.language_combo = QComboBox()
        self.language_combo.setObjectName("headerCombo")
        self.language_combo.addItem("English", "en")
        self.language_combo.addItem("العربية", "ar")
        self.language_combo.currentIndexChanged.connect(self._language_changed)
        language_layout.addWidget(self.language_label)
        language_layout.addWidget(self.language_combo)
        header_layout.addLayout(language_layout)

        self.file_group = QGroupBox()
        file_layout = QVBoxLayout(self.file_group)
        file_layout.setContentsMargins(14, 16, 14, 14)
        file_layout.setSpacing(10)
        file_row = QHBoxLayout()
        file_row.setSpacing(8)
        self.file_label = QLabel()
        self.file_label.setObjectName("fieldLabel")
        self.file_edit = QLineEdit()
        self.file_edit.setReadOnly(True)
        self.file_edit.setPlaceholderText("—")
        self.browse_button = QPushButton()
        self.browse_button.setObjectName("secondaryButton")
        self.browse_button.clicked.connect(self._browse)
        file_row.addWidget(self.file_label)
        file_row.addWidget(self.file_edit, 1)
        file_row.addWidget(self.browse_button)
        file_layout.addLayout(file_row)

        self.drop_frame = QFrame()
        self.drop_frame.setObjectName("dropFrame")
        drop_layout = QVBoxLayout(self.drop_frame)
        drop_layout.setContentsMargins(16, 14, 16, 14)
        self.drop_label = QLabel()
        self.drop_label.setObjectName("dropTitle")
        self.drop_label.setAlignment(Qt.AlignCenter)
        self.drop_label.setMinimumHeight(32)
        self.drop_hint = QLabel()
        self.drop_hint.setObjectName("dropHint")
        self.drop_hint.setAlignment(Qt.AlignCenter)
        drop_layout.addWidget(self.drop_label)
        drop_layout.addWidget(self.drop_hint)
        file_layout.addWidget(self.drop_frame)
        self.info_label = QLabel()
        self.info_label.setObjectName("infoLabel")
        self.info_label.setWordWrap(True)
        file_layout.addWidget(self.info_label)

        self.processing_group = QGroupBox()
        processing_layout = QVBoxLayout(self.processing_group)
        processing_layout.setContentsMargins(14, 16, 14, 14)
        processing_layout.setSpacing(10)
        preset_row = QHBoxLayout()
        preset_row.setSpacing(8)
        self.preset_label = QLabel()
        self.preset_label.setObjectName("fieldLabel")
        self.preset_combo = QComboBox()
        for preset in PRESETS:
            self.preset_combo.addItem(preset.name, preset.id)
        self.preset_combo.currentIndexChanged.connect(self._preset_changed)
        preset_row.addWidget(self.preset_label)
        preset_row.addWidget(self.preset_combo, 1)
        processing_layout.addLayout(preset_row)
        description_panel = QFrame()
        description_panel.setObjectName("softPanel")
        description_layout = QVBoxLayout(description_panel)
        description_layout.setContentsMargins(10, 8, 10, 8)
        self.preset_description = QLabel()
        self.preset_description.setObjectName("softPanelText")
        self.preset_description.setWordWrap(True)
        description_layout.addWidget(self.preset_description)
        processing_layout.addWidget(description_panel)

        self.advanced_group = QGroupBox()
        advanced_layout = QVBoxLayout(self.advanced_group)
        advanced_layout.setContentsMargins(14, 16, 14, 14)
        advanced_layout.setSpacing(10)
        self.custom_check = QCheckBox()
        self.custom_check.toggled.connect(self._custom_toggled)
        advanced_layout.addWidget(self.custom_check)
        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        form.setColumnStretch(1, 1)
        form.setColumnStretch(3, 1)
        self.denoise_spin = QDoubleSpinBox()
        self.denoise_spin.setRange(0, 40)
        self.denoise_spin.setDecimals(1)
        self.highpass_spin = QSpinBox()
        self.highpass_spin.setRange(0, 1000)
        self.lowpass_spin = QSpinBox()
        self.lowpass_spin.setRange(0, 20000)
        self.eq_spin = QDoubleSpinBox()
        self.eq_spin.setRange(-12, 12)
        self.eq_spin.setDecimals(1)
        self.volume_spin = QDoubleSpinBox()
        self.volume_spin.setRange(0.25, 4)
        self.volume_spin.setDecimals(2)
        self.volume_spin.setSingleStep(0.05)
        self.denoise_label = QLabel()
        self.highpass_label = QLabel()
        self.lowpass_label = QLabel()
        self.eq_label = QLabel()
        self.volume_label = QLabel()
        for label in (self.denoise_label, self.highpass_label, self.lowpass_label, self.eq_label, self.volume_label):
            label.setObjectName("fieldLabel")
        form.addWidget(self.denoise_label, 0, 0)
        form.addWidget(self.denoise_spin, 0, 1)
        form.addWidget(self.highpass_label, 0, 2)
        form.addWidget(self.highpass_spin, 0, 3)
        form.addWidget(self.lowpass_label, 1, 0)
        form.addWidget(self.lowpass_spin, 1, 1)
        form.addWidget(self.eq_label, 1, 2)
        form.addWidget(self.eq_spin, 1, 3)
        form.addWidget(self.volume_label, 2, 0)
        form.addWidget(self.volume_spin, 2, 1)
        advanced_layout.addLayout(form)
        checks = QGridLayout()
        checks.setHorizontalSpacing(18)
        self.hum_check = QCheckBox()
        self.compressor_check = QCheckBox()
        self.loudnorm_check = QCheckBox()
        self.deesser_check = QCheckBox()
        checks.addWidget(self.hum_check, 0, 0)
        checks.addWidget(self.compressor_check, 0, 1)
        checks.addWidget(self.loudnorm_check, 1, 0)
        checks.addWidget(self.deesser_check, 1, 1)
        advanced_layout.addLayout(checks)
        self._advanced_widgets = [
            self.denoise_spin, self.highpass_spin, self.lowpass_spin, self.eq_spin,
            self.volume_spin, self.hum_check, self.compressor_check,
            self.loudnorm_check, self.deesser_check,
        ]

        self.preview_group = QGroupBox()
        preview_layout = QVBoxLayout(self.preview_group)
        preview_layout.setContentsMargins(14, 16, 14, 14)
        preview_layout.setSpacing(10)
        preview_row = QHBoxLayout()
        preview_row.setSpacing(8)
        self.preview_start_label = QLabel()
        self.preview_start_label.setObjectName("fieldLabel")
        self.preview_start_spin = QDoubleSpinBox()
        self.preview_start_spin.setRange(0, 86400)
        self.preview_start_spin.setDecimals(1)
        self.preview_start_spin.setSingleStep(0.5)
        self.preview_duration_label = QLabel()
        self.preview_duration_label.setObjectName("fieldLabel")
        self.preview_duration_spin = QDoubleSpinBox()
        self.preview_duration_spin.setRange(1, 60)
        self.preview_duration_spin.setValue(8)
        self.preview_duration_spin.setDecimals(1)
        self.preview_duration_spin.setSingleStep(0.5)
        self.preview_start_spin.valueChanged.connect(self._sync_preview_bounds)
        preview_row.addWidget(self.preview_start_label)
        preview_row.addWidget(self.preview_start_spin, 1)
        preview_row.addSpacing(10)
        preview_row.addWidget(self.preview_duration_label)
        preview_row.addWidget(self.preview_duration_spin, 1)
        preview_layout.addLayout(preview_row)
        preview_buttons = QHBoxLayout()
        preview_buttons.setSpacing(8)
        self.preview_render_button = QPushButton()
        self.preview_render_button.setObjectName("secondaryButton")
        self.preview_render_button.clicked.connect(self._start_preview)
        self.preview_play_button = QPushButton()
        self.preview_play_button.setObjectName("ghostButton")
        self.preview_play_button.clicked.connect(self._toggle_preview)
        self.preview_play_button.setEnabled(False)
        self.preview_stop_button = QPushButton()
        self.preview_stop_button.setObjectName("ghostButton")
        self.preview_stop_button.clicked.connect(self._stop_preview)
        self.preview_stop_button.setEnabled(False)
        preview_buttons.addWidget(self.preview_render_button)
        preview_buttons.addWidget(self.preview_play_button)
        preview_buttons.addWidget(self.preview_stop_button)
        preview_buttons.addStretch(1)
        preview_layout.addLayout(preview_buttons)
        self.preview_slider = QSlider(Qt.Horizontal)
        self.preview_slider.setRange(0, 0)
        self.preview_slider.sliderMoved.connect(self.media_player.setPosition)
        preview_layout.addWidget(self.preview_slider)

        self.output_group = QGroupBox()
        output_layout = QVBoxLayout(self.output_group)
        output_layout.setContentsMargins(14, 16, 14, 14)
        output_layout.setSpacing(8)
        self.output_hint = QLabel()
        self.output_hint.setObjectName("sectionHint")
        self.output_hint.setWordWrap(True)
        self.output_path_label = QLabel()
        self.output_path_label.setObjectName("outputPath")
        self.output_path_label.setWordWrap(True)
        output_layout.addWidget(self.output_hint)
        output_layout.addWidget(self.output_path_label)

        self.process_button = QPushButton()
        self.process_button.setObjectName("primaryButton")
        self.process_button.clicked.connect(self._start_processing)
        self.cancel_button = QPushButton()
        self.cancel_button.setObjectName("cancelButton")
        self.cancel_button.clicked.connect(self._cancel_processing)
        self.cancel_button.setEnabled(False)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.process_button)
        output_layout.addLayout(buttons)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        self.status_label = QLabel()
        self.status_label.setObjectName("statusLabel")
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setMaximumHeight(120)
        self.log_edit.setVisible(False)
        self.log_label = QToolButton()
        self.log_label.setObjectName("logToggle")
        self.log_label.setCheckable(True)
        self.log_label.setChecked(False)
        self.log_label.toggled.connect(lambda checked: self.log_edit.setVisible(checked))

        content = QWidget()
        content.setObjectName("content")
        content.setMinimumWidth(720)
        content.setMaximumWidth(1080)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 18)
        content_layout.setSpacing(12)
        content_layout.addWidget(self.file_group)
        content_layout.addWidget(self.processing_group)
        content_layout.addWidget(self.advanced_group)
        content_layout.addWidget(self.preview_group)
        content_layout.addWidget(self.output_group)
        content_layout.addWidget(self.progress_bar)
        content_layout.addWidget(self.status_label)
        content_layout.addWidget(self.log_label)
        content_layout.addWidget(self.log_edit)

        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll_container = QWidget()
        scroll_container_layout = QHBoxLayout(scroll_container)
        scroll_container_layout.setContentsMargins(0, 0, 0, 0)
        scroll_container_layout.addWidget(content, 0, Qt.AlignHCenter | Qt.AlignTop)
        scroll.setWidget(scroll_container)

        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(24, 20, 24, 14)
        page_layout.setSpacing(12)
        page_layout.addWidget(header)
        page_layout.addWidget(scroll, 1)
        self.setCentralWidget(page)

    def _restore_settings(self) -> None:
        index = self.language_combo.findData(self.language_code); self.language_combo.setCurrentIndex(index if index >= 0 else 1)
        preset_id = str(self.settings_store.value("preset", "speech")); preset_index = self.preset_combo.findData(preset_id); self.preset_combo.setCurrentIndex(preset_index if preset_index >= 0 else 1)
        self.custom_check.setChecked(self.settings_store.value("custom", False, type=bool))

    def _t(self, key: str) -> str:
        return TEXT[self.language_code].get(key, key)

    def retranslate_ui(self) -> None:
        self.setWindowTitle("FixSound"); self.title_label.setText(self._t("title")); self.subtitle_label.setText(self._t("subtitle")); self.language_label.setText(self._t("language"))
        self.file_group.setTitle(self._t("file")); self.file_label.setText(self._t("file")); self.browse_button.setText(self._t("browse")); self.drop_label.setText(self._t("drop")); self.drop_hint.setText(self._t("supported"))
        self.processing_group.setTitle(self._t("preset")); self.preset_label.setText(self._t("preset")); self.advanced_group.setTitle(self._t("advanced")); self.custom_check.setText(self._t("custom"))
        self.denoise_label.setText(self._t("denoise")); self.highpass_label.setText(self._t("highpass")); self.lowpass_label.setText(self._t("lowpass")); self.eq_label.setText(self._t("eq")); self.volume_label.setText(self._t("volume"))
        self.hum_check.setText(self._t("hum")); self.compressor_check.setText(self._t("compressor")); self.loudnorm_check.setText(self._t("loudnorm")); self.deesser_check.setText(self._t("deesser"))
        self.output_group.setTitle(self._t("output")); self.output_hint.setText(self._t("output_hint")); self.preview_group.setTitle(self._t("preview")); self.preview_start_label.setText(self._t("preview_start")); self.preview_duration_label.setText(self._t("preview_duration")); self.preview_render_button.setText(self._t("render_preview")); self.preview_play_button.setText(self._t("play_pause")); self.preview_stop_button.setText(self._t("stop")); self.process_button.setText(self._t("improve")); self.cancel_button.setText(self._t("cancel")); self.status_label.setText(self._t("ready")); self.log_label.setText(self._t("log"))
        for index, preset in enumerate(PRESETS): self.preset_combo.setItemText(index, self._preset_display_name(preset.id))
        self._preset_changed(self.preset_combo.currentIndex()); self._refresh_output_label(); self._update_info_label(); self._sync_preview_bounds()

    def _preset_display_name(self, preset_id: str) -> str:
        ar_names = {"light": "تنظيف خفيف", "speech": "وضوح الكلام", "strong": "إزالة ضجيج قوية", "hum": "طنين كهربائي", "loudness": "توازن مستوى الصوت", "low-volume": "تسجيل منخفض"}
        return ar_names[preset_id] if self.language_code == "ar" else get_preset(preset_id).name

    def _language_changed(self, _index: int) -> None:
        self.language_code = str(self.language_combo.currentData() or "en"); self.settings_store.setValue("language", self.language_code)
        self.setLayoutDirection(Qt.RightToLeft if self.language_code == "ar" else Qt.LeftToRight); self.retranslate_ui()

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, self._t("select_title"), "", self._t("select_filter"))
        if path: self._select_file(Path(path))

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls() and any(url.isLocalFile() for url in event.mimeData().urls()): event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        for url in event.mimeData().urls():
            if url.isLocalFile(): self._select_file(Path(url.toLocalFile())); event.acceptProposedAction(); return

    def _select_file(self, path: Path) -> None:
        self._stop_preview(delete=True)
        self.selected_path = path; self.selected_info = None; self.file_edit.setText(str(path)); self.status_label.setText(self._t("analyzing")); self._append_log(f"Analyzing: {path}")
        try:
            self.selected_info = media_info(path); self.status_label.setText(self._t("ready")); self._append_log("Media analysis completed.")
        except DependencyError:
            self.status_label.setText(self._t("missing_engine")); QMessageBox.critical(self, self._t("error"), self._t("missing_engine"))
        except ProcessingError as exc:
            self.status_label.setText(str(exc)); QMessageBox.warning(self, self._t("error"), str(exc))
        self._refresh_output_label(); self._update_info_label(); self._sync_preview_bounds()

    def _update_info_label(self) -> None:
        if not self.selected_info: self.info_label.setText(self._t("no_info")); return
        info = self.selected_info; size = f"{info.width}×{info.height}" if info.width and info.height else "video"; audio = info.audio_codec or "audio"
        self.info_label.setText(self._t("video_info").format(size=size, duration=info.duration_text, audio=audio, rate=info.sample_rate or "?"))

    def _sync_preview_bounds(self) -> None:
        if not self.selected_info:
            self.preview_start_spin.setMaximum(86400)
            return
        self.preview_start_spin.setMaximum(max(0.0, self.selected_info.duration))
        available = max(1.0, min(60.0, self.selected_info.duration - self.preview_start_spin.value()))
        self.preview_duration_spin.setMaximum(available)
        if self.preview_duration_spin.value() > available:
            self.preview_duration_spin.setValue(available)

    def _start_preview(self) -> None:
        if not self.selected_path or not self.selected_info:
            QMessageBox.information(self, self._t("error"), self._t("choose_file"))
            return
        if self.preview_thread and self.preview_thread.isRunning():
            return
        try:
            settings = self._settings_for_job()
            settings.validate()
        except ValueError as exc:
            QMessageBox.warning(self, self._t("error"), f"{self._t('invalid')}\n{exc}")
            return
        self._stop_preview(delete=True)
        self.preview_thread = QThread(self)
        self.preview_worker = PreviewWorker(
            self.selected_path,
            settings,
            self.preview_start_spin.value(),
            self.preview_duration_spin.value(),
        )
        self.preview_worker.moveToThread(self.preview_thread)
        self.preview_worker.finished.connect(self._preview_finished)
        self.preview_worker.failed.connect(self._preview_failed)
        self.preview_worker.finished.connect(self.preview_thread.quit)
        self.preview_worker.failed.connect(self.preview_thread.quit)
        self.preview_worker.finished.connect(self.preview_worker.deleteLater)
        self.preview_worker.failed.connect(self.preview_worker.deleteLater)
        self.preview_thread.finished.connect(self._preview_thread_finished)
        self.preview_thread.started.connect(self.preview_worker.run)
        self.preview_render_button.setEnabled(False)
        self.preview_play_button.setEnabled(False)
        self.preview_stop_button.setEnabled(False)
        self.status_label.setText(self._t("previewing"))
        self._append_log("Rendering audio preview.")
        self.preview_thread.start()

    @Slot(str)
    def _preview_finished(self, path: str) -> None:
        self.preview_path = Path(path)
        self.media_player.setSource(QUrl.fromLocalFile(path))
        self.preview_play_button.setEnabled(True)
        self.preview_stop_button.setEnabled(True)
        self.status_label.setText(self._t("preview_ready"))
        self._append_log(f"Preview ready: {path}")
        self.media_player.play()

    @Slot(str)
    def _preview_failed(self, detail: str) -> None:
        self.status_label.setText(self._t("preview_error"))
        self._append_log(detail)
        QMessageBox.warning(self, self._t("preview_error"), detail)

    def _preview_thread_finished(self) -> None:
        self.preview_render_button.setEnabled(True)
        if self.preview_thread:
            self.preview_thread.deleteLater()
        self.preview_thread = None
        self.preview_worker = None
        if self._close_after_preview:
            self._close_after_preview = False
            self.close()

    def _toggle_preview(self) -> None:
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
        else:
            self.media_player.play()

    def _stop_preview(self, delete: bool = False) -> None:
        self.media_player.stop()
        self.preview_slider.setValue(0)
        if delete and self.preview_path:
            remove_preview(self.preview_path)
            self.preview_path = None
            self.media_player.setSource(QUrl())
            self.preview_play_button.setEnabled(False)
            self.preview_stop_button.setEnabled(False)

    def _preview_position_changed(self, position: int) -> None:
        if not self.preview_slider.isSliderDown():
            self.preview_slider.setValue(position)

    def _preview_duration_changed(self, duration: int) -> None:
        self.preview_slider.setRange(0, max(0, duration))
    def _refresh_output_label(self) -> None:
        self.output_path_label.setText(str(output_path_for(self.selected_path)) if self.selected_path else self._t("no_info"))

    def _preset_changed(self, index: int) -> None:
        if index < 0: return
        preset = get_preset(str(self.preset_combo.itemData(index))); self.preset_description.setText(preset.description); self._set_controls(preset.settings); self.settings_store.setValue("preset", preset.id)

    def _set_controls(self, settings: AudioSettings) -> None:
        for control, value in ((self.denoise_spin, settings.denoise), (self.highpass_spin, settings.highpass_hz), (self.lowpass_spin, settings.lowpass_hz), (self.eq_spin, settings.equalizer_gain_db), (self.volume_spin, settings.volume)):
            control.blockSignals(True); control.setValue(value); control.blockSignals(False)
        for control, value in ((self.hum_check, settings.hum_removal), (self.compressor_check, settings.compressor), (self.loudnorm_check, settings.loudnorm), (self.deesser_check, settings.deesser)):
            control.blockSignals(True); control.setChecked(value); control.blockSignals(False)

    def _custom_toggled(self, enabled: bool) -> None:
        for widget in self._advanced_widgets: widget.setEnabled(enabled)
        self.settings_store.setValue("custom", enabled)

    def _settings_from_controls(self) -> AudioSettings:
        return AudioSettings(denoise=self.denoise_spin.value(), hum_removal=self.hum_check.isChecked(), highpass_hz=self.highpass_spin.value(), lowpass_hz=self.lowpass_spin.value(), equalizer_gain_db=self.eq_spin.value(), compressor=self.compressor_check.isChecked(), loudnorm=self.loudnorm_check.isChecked(), deesser=self.deesser_check.isChecked(), volume=self.volume_spin.value())

    def _settings_for_job(self) -> AudioSettings:
        return self._settings_from_controls() if self.custom_check.isChecked() else get_preset(str(self.preset_combo.currentData())).settings

    def _start_processing(self) -> None:
        if not self.selected_path or not self.selected_info:
            QMessageBox.information(self, self._t("error"), self._t("choose_file")); return
        try: settings = self._settings_for_job(); settings.validate()
        except ValueError as exc:
            QMessageBox.warning(self, self._t("error"), f"{self._t('invalid')}\n{exc}"); return
        self.cancel_event = threading.Event(); self.thread = QThread(self); self.worker = ProcessingWorker(self.selected_path, settings, self.cancel_event); self.worker.moveToThread(self.thread)
        self.worker.progress.connect(self.progress_bar.setValue); self.worker.message.connect(self._append_log); self.worker.finished.connect(self._processing_finished); self.worker.failed.connect(self._processing_failed)
        self.worker.finished.connect(self.thread.quit); self.worker.failed.connect(self.thread.quit); self.worker.finished.connect(self.worker.deleteLater); self.worker.failed.connect(self.worker.deleteLater); self.thread.finished.connect(self._thread_finished); self.thread.started.connect(self.worker.run)
        self.process_button.setEnabled(False); self.cancel_button.setEnabled(True); self.progress_bar.setValue(0); self.status_label.setText(self._t("analyzing")); self._append_log("Processing started."); self.thread.start()

    def _cancel_processing(self) -> None:
        if self.cancel_event: self.cancel_event.set(); self.status_label.setText(self._t("cancel")); self._append_log("Cancellation requested."); self.cancel_button.setEnabled(False)

    @Slot(object)
    def _processing_finished(self, result: ProcessingResult) -> None:
        self.progress_bar.setValue(100); self.status_label.setText(self._t("success").format(path=result.output_path)); self._append_log(f"Created: {result.output_path}")

    @Slot(str, bool)
    def _processing_failed(self, detail: str, cancelled: bool) -> None:
        self.status_label.setText(self._t("cancelled") if cancelled else detail); self._append_log(detail)
        if not cancelled: QMessageBox.critical(self, self._t("error"), detail)

    def _thread_finished(self) -> None:
        self.process_button.setEnabled(True); self.cancel_button.setEnabled(False)
        if self.thread: self.thread.deleteLater()
        self.thread = None; self.worker = None

    def _append_log(self, text: str) -> None:
        self.log_edit.append(text)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.thread and self.thread.isRunning(): self._cancel_processing(); event.ignore(); return
        if self.preview_thread and self.preview_thread.isRunning():
            self._close_after_preview = True
            self.media_player.stop()
            event.ignore()
            return
        self._stop_preview(delete=True)
        self.settings_store.setValue("language", self.language_code); event.accept()

