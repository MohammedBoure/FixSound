from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QSettings, QThread, Qt, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QScrollArea,
    QSlider,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core.analysis import AnalysisError, analyze_audio, cached_waveform
from ..core.engines import DeepFilterEngine
from ..core.models import AudioAnalysis, AudioSettings, MediaInfo, PreviewRequest
from ..core.presets import PRESETS, get_preset
from ..core.preview import PreviewError, remove_preview, render_preview
from ..core.processor import ProcessingCancelled, ProcessingError, ProcessingResult, VideoProcessor, media_info, output_path_for
from .styles import APP_STYLESHEET
from .waveform_widget import AudioWaveformWidget


TEXT = {
    "en": {
        "title": "FixSound", "subtitle": "Professional speech enhancement for your videos", "language": "Language",
        "file": "1. Video and analysis", "browse": "Browse...", "drop": "Drop a video here or choose Browse",
        "supported": "The original file is never overwritten.", "preset": "2. Enhancement profile", "advanced": "3. Professional controls",
        "custom": "Use advanced custom settings", "denoise": "Noise reduction (dB)", "hum": "Remove electrical hum",
        "highpass": "High-pass (Hz)", "lowpass": "Low-pass (Hz)", "eq": "Speech presence (dB)",
        "compressor": "Dynamic compressor", "loudnorm": "Loudness normalization", "deesser": "Reduce sibilance",
        "volume": "Output gain", "output": "4. Export", "output_hint": "A new MP4 file will be created beside the source.",
        "improve": "Improve speech", "cancel": "Cancel", "ready": "Ready", "choose_file": "Choose a video file first.",
        "analyzing": "Analyzing audio...", "video_info": "Video: {size} | {duration} | Audio: {audio} | {rate} Hz",
        "no_info": "No media selected", "success": "Finished with {engine}: {path}", "cancelled": "Processing cancelled.",
        "error": "Error", "select_title": "Select video", "select_filter": "Video files (*.mp4 *.mkv *.mov *.avi *.webm);;All files (*)",
        "invalid": "Please correct the advanced settings before processing.",
        "missing_engine": "FFmpeg is not available. Put ffmpeg.exe and ffprobe.exe in vendor\\ffmpeg.", "log": "Activity log",
        "preview": "Audio preview", "preview_start": "Start (seconds)", "preview_duration": "Duration (seconds)",
        "preview_original": "Listen original", "render_preview": "Render enhanced", "play_pause": "Play / Pause", "stop": "Stop", "compare": "A / B compare",
        "previewing": "Rendering preview...", "preview_ready": "Preview ready", "preview_error": "Preview error", "waveform_hint": "Drag across the waveform to select a section for listening.",
        "analysis": "Audio diagnosis", "analysis_pending": "Analysis is running...", "analysis_failed": "Analysis unavailable: {detail}",
        "analysis_report": "Noise {noise} | Speech {speech}% | Loudness {lufs} | Peak {peak} | Hum {hum} | Clipping {clipping}",
        "unknown": "-", "yes": "yes", "no": "no", "engine": "Processing engine", "engine_auto": "Smart / automatic", "engine_professional": "Professional (DeepFilterNet)", "engine_fast": "Fast FFmpeg", "speech_focus": "Speech focus", "dry_wet": "Original mix", "target_lufs": "Target loudness (LUFS)", "limiter": "Prevent clipping", "dereverb": "Reduce room echo", "engine_ready": "Professional engine ready", "engine_missing": "Professional engine unavailable; fast fallback will be used.",
        "stage_analysis": "Analyzing audio", "stage_extract": "Extracting audio", "stage_enhance": "Enhancing speech", "stage_mux": "Rebuilding video",
    },
    "ar": {
        "title": "FixSound", "subtitle": "تحسين الكلام البشري باحترافية", "language": "اللغة",
        "file": "1. الفيديو والتحليل", "browse": "اختيار...", "drop": "أسقط الفيديو هنا أو اضغط اختيار",
        "supported": "لن يتم استبدال الملف الأصلي.", "preset": "2. نمط التحسين", "advanced": "3. إعدادات احترافية",
        "custom": "استخدام الإعدادات المتقدمة", "denoise": "إزالة الضوضاء (ديسيبل)", "hum": "إزالة الطنين الكهربائي",
        "highpass": "مرشح ترددات منخفضة (هرتز)", "lowpass": "مرشح ترددات عالية (هرتز)", "eq": "وضوح الكلام (ديسيبل)",
        "compressor": "ضغط النطاق الديناميكي", "loudnorm": "موازنة مستوى الصوت", "deesser": "تقليل أصوات السين والشين",
        "volume": "كسب الإخراج", "output": "4. التصدير", "output_hint": "سيتم إنشاء ملف MP4 جديد بجانب الملف الأصلي.",
        "improve": "تحسين الكلام", "cancel": "إلغاء", "ready": "جاهز", "choose_file": "اختر ملف فيديو أولاً.",
        "analyzing": "جارٍ تحليل الصوت...", "video_info": "الفيديو: {size} | {duration} | الصوت: {audio} | {rate} هرتز",
        "no_info": "لم يتم اختيار ملف", "success": "اكتملت باستخدام {engine}: {path}", "cancelled": "تم إلغاء المعالجة.",
        "error": "خطأ", "select_title": "اختيار فيديو", "select_filter": "ملفات الفيديو (*.mp4 *.mkv *.mov *.avi *.webm);;كل الملفات (*)",
        "invalid": "صحح الإعدادات المتقدمة قبل بدء المعالجة.", "missing_engine": "FFmpeg غير متوفر.", "log": "سجل النشاط",
        "preview": "المعاينة الصوتية", "preview_start": "البداية (ثوانٍ)", "preview_duration": "المدة (ثوانٍ)",
        "preview_original": "سماع الأصلي", "render_preview": "إنشاء المحسن", "play_pause": "تشغيل / إيقاف", "stop": "إيقاف", "compare": "مقارنة A / B",
        "previewing": "جارٍ إنشاء المعاينة...", "preview_ready": "المعاينة جاهزة", "preview_error": "خطأ في المعاينة", "waveform_hint": "اسحب فوق الموجة لتحديد مقطع للاستماع.",
        "analysis": "تشخيص الصوت", "analysis_pending": "جارٍ تحليل الصوت...", "analysis_failed": "تعذر التحليل: {detail}",
        "analysis_report": "الضوضاء {noise} | الكلام {speech}% | الصوت {lufs} | الذروة {peak} | الطنين {hum} | قصم {clipping}",
        "unknown": "-", "yes": "نعم", "no": "لا", "engine": "محرك المعالجة", "engine_auto": "ذكي / تلقائي", "engine_professional": "احترافي DeepFilterNet", "engine_fast": "FFmpeg سريع", "speech_focus": "تركيز الكلام", "dry_wet": "مزج الأصلي", "target_lufs": "مستوى مستهدف (LUFS)", "limiter": "منع القصم", "dereverb": "تقليل صدى الغرفة", "engine_ready": "المحرك الاحترافي جاهز", "engine_missing": "المحرك الاحترافي غير متوفر؛ سيتم استخدام الوضع السريع.",
        "stage_analysis": "تحليل الصوت", "stage_extract": "استخراج الصوت", "stage_enhance": "تحسين الكلام", "stage_mux": "إعادة بناء الفيديو",
    },
}


PRESET_AR_NAMES = {"light": "تنظيف خفيف", "speech": "وضوح الكلام", "strong": "إزالة ضوضاء قوية", "hum": "طنين كهربائي", "loudness": "توازن مستوى الصوت", "low-volume": "تسجيل منخفض"}
PRESET_AR_DESC = {"light": "تنظيف هادئ مع الحفاظ على طبيعية الصوت.", "speech": "نمط متوازن للمحادثات والمقابلات.", "strong": "تنقية قوية للضوضاء المستمرة.", "hum": "تقليل الطنين الكهربائي وموازنة الصوت.", "loudness": "رفع الصوت وجعل مستواه أكثر ثباتاً.", "low-volume": "للتسجيلات المنخفضة الصوت."}


class ProcessingWorker(QObject):
    progress = Signal(int)
    message = Signal(str)
    finished = Signal(object)
    failed = Signal(str, bool)

    def __init__(self, input_path: Path, settings: AudioSettings, cancel_event: threading.Event) -> None:
        super().__init__()
        self.input_path, self.settings, self.cancel_event = input_path, settings, cancel_event
        self.processor = VideoProcessor()

    @Slot()
    def run(self) -> None:
        try:
            result = self.processor.process(self.input_path, self.settings, progress=lambda value: self.progress.emit(int(value * 100)), message=self.message.emit, cancel_event=self.cancel_event)
            self.finished.emit(result)
        except ProcessingCancelled as exc:
            self.failed.emit(str(exc), True)
        except Exception as exc:
            self.failed.emit(str(exc), False)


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
            output = render_preview(self.request, cancel_event=self.cancel_event)
            self.finished.emit(str(output), self.request.kind)
        except Exception as exc:
            self.failed.emit(str(exc), self.request.kind)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.settings_store = QSettings("MohammedBoure", "FixSound")
        self.language_code = str(self.settings_store.value("language", "ar"))
        self.selected_path: Path | None = None
        self.selected_info: MediaInfo | None = None
        self.audio_analysis: AudioAnalysis | None = None
        self.analysis_thread: QThread | None = None
        self.analysis_worker: AnalysisWorker | None = None
        self.analysis_cancel_event: threading.Event | None = None
        self.thread: QThread | None = None
        self.worker: ProcessingWorker | None = None
        self.cancel_event: threading.Event | None = None
        self.preview_thread: QThread | None = None
        self.preview_worker: PreviewWorker | None = None
        self.preview_cancel_event: threading.Event | None = None
        self.original_preview_path: Path | None = None
        self.enhanced_preview_path: Path | None = None
        self.current_preview_kind = "enhanced"
        self._close_after_preview = False
        self._close_after_analysis = False
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(1.0)
        self.media_player = QMediaPlayer(self)
        self.media_player.setAudioOutput(self.audio_output)
        self._build_ui()
        self._restore_settings()
        self.retranslate_ui()
        self.setAcceptDrops(True)
        self.media_player.positionChanged.connect(self._preview_position_changed)
        self.media_player.durationChanged.connect(self._preview_duration_changed)
        self.setStyleSheet(APP_STYLESHEET)
        self._refresh_engine_status()

    def _build_ui(self) -> None:
        self.setMinimumSize(800, 760)
        self.resize(1020, 900)
        header = QFrame(); header.setObjectName("headerCard")
        header_layout = QHBoxLayout(header); header_layout.setContentsMargins(20, 16, 20, 16); header_layout.setSpacing(14)
        self.brand_mark = QLabel("FS"); self.brand_mark.setObjectName("brandMark"); self.brand_mark.setAlignment(Qt.AlignCenter); self.brand_mark.setFixedSize(52, 52); header_layout.addWidget(self.brand_mark)
        title_layout = QVBoxLayout(); title_layout.setSpacing(2)
        self.title_label = QLabel(); self.title_label.setObjectName("brandTitle"); self.subtitle_label = QLabel(); self.subtitle_label.setObjectName("brandSubtitle")
        title_layout.addWidget(self.title_label); title_layout.addWidget(self.subtitle_label); header_layout.addLayout(title_layout); header_layout.addStretch(1)
        language_layout = QVBoxLayout(); self.language_label = QLabel(); self.language_label.setObjectName("headerCaption"); self.language_combo = QComboBox(); self.language_combo.setObjectName("headerCombo")
        self.language_combo.addItem("English", "en"); self.language_combo.addItem("\u0627\u0644\u0639\u0631\u0628\u064a\u0629", "ar"); self.language_combo.currentIndexChanged.connect(self._language_changed)
        language_layout.addWidget(self.language_label); language_layout.addWidget(self.language_combo); header_layout.addLayout(language_layout)

        self.file_group = QGroupBox(); file_layout = QVBoxLayout(self.file_group); file_layout.setContentsMargins(14, 16, 14, 14); file_layout.setSpacing(9)
        file_row = QHBoxLayout(); self.file_label = QLabel(); self.file_label.setObjectName("fieldLabel"); self.file_edit = QLineEdit(); self.file_edit.setReadOnly(True); self.file_edit.setPlaceholderText("-")
        self.browse_button = QPushButton(); self.browse_button.setObjectName("secondaryButton"); self.browse_button.clicked.connect(self._browse)
        file_row.addWidget(self.file_label); file_row.addWidget(self.file_edit, 1); file_row.addWidget(self.browse_button); file_layout.addLayout(file_row)
        self.drop_frame = QFrame(); self.drop_frame.setObjectName("dropFrame"); drop_layout = QVBoxLayout(self.drop_frame); drop_layout.setContentsMargins(16, 14, 16, 14)
        self.drop_label = QLabel(); self.drop_label.setObjectName("dropTitle"); self.drop_label.setAlignment(Qt.AlignCenter); self.drop_hint = QLabel(); self.drop_hint.setObjectName("dropHint"); self.drop_hint.setAlignment(Qt.AlignCenter)
        drop_layout.addWidget(self.drop_label); drop_layout.addWidget(self.drop_hint); file_layout.addWidget(self.drop_frame)
        self.info_label = QLabel(); self.info_label.setObjectName("infoLabel"); self.info_label.setWordWrap(True); file_layout.addWidget(self.info_label)
        self.analysis_label = QLabel(); self.analysis_label.setObjectName("analysisLabel"); self.analysis_label.setWordWrap(True); file_layout.addWidget(self.analysis_label)
        self.engine_status_label = QLabel(); self.engine_status_label.setObjectName("engineStatus"); self.engine_status_label.setWordWrap(True); file_layout.addWidget(self.engine_status_label)

        self.processing_group = QGroupBox(); processing_layout = QVBoxLayout(self.processing_group); processing_layout.setContentsMargins(14, 16, 14, 14); processing_layout.setSpacing(9)
        preset_row = QHBoxLayout(); self.preset_label = QLabel(); self.preset_label.setObjectName("fieldLabel"); self.preset_combo = QComboBox()
        for preset in PRESETS: self.preset_combo.addItem(preset.name, preset.id)
        self.preset_combo.currentIndexChanged.connect(self._preset_changed); preset_row.addWidget(self.preset_label); preset_row.addWidget(self.preset_combo, 1); processing_layout.addLayout(preset_row)
        description_panel = QFrame(); description_panel.setObjectName("softPanel"); description_layout = QVBoxLayout(description_panel); description_layout.setContentsMargins(10, 8, 10, 8); self.preset_description = QLabel(); self.preset_description.setObjectName("softPanelText"); self.preset_description.setWordWrap(True); description_layout.addWidget(self.preset_description); processing_layout.addWidget(description_panel)

        self.advanced_group = QGroupBox(); advanced_layout = QVBoxLayout(self.advanced_group); advanced_layout.setContentsMargins(14, 16, 14, 14); advanced_layout.setSpacing(9)
        self.custom_check = QCheckBox(); self.custom_check.toggled.connect(self._custom_toggled); advanced_layout.addWidget(self.custom_check)
        form = QGridLayout(); form.setHorizontalSpacing(10); form.setVerticalSpacing(8); form.setColumnStretch(1, 1); form.setColumnStretch(3, 1)
        self.engine_label = QLabel(); self.engine_label.setObjectName("fieldLabel"); self.engine_combo = QComboBox(); self.engine_combo.addItem("Smart / automatic", "auto"); self.engine_combo.addItem("Professional", "deepfilter"); self.engine_combo.addItem("Fast FFmpeg", "ffmpeg")
        form.addWidget(self.engine_label, 0, 0); form.addWidget(self.engine_combo, 0, 1, 1, 3)
        self.denoise_spin = QDoubleSpinBox(); self.denoise_spin.setRange(0, 40); self.denoise_spin.setDecimals(1); self.highpass_spin = QDoubleSpinBox(); self.highpass_spin.setRange(0, 1000); self.highpass_spin.setDecimals(0); self.lowpass_spin = QDoubleSpinBox(); self.lowpass_spin.setRange(0, 20000); self.lowpass_spin.setDecimals(0); self.eq_spin = QDoubleSpinBox(); self.eq_spin.setRange(-12, 12); self.eq_spin.setDecimals(1); self.volume_spin = QDoubleSpinBox(); self.volume_spin.setRange(0.25, 4); self.volume_spin.setDecimals(2); self.volume_spin.setSingleStep(0.05); self.speech_focus_spin = QDoubleSpinBox(); self.speech_focus_spin.setRange(0, 1); self.speech_focus_spin.setDecimals(2); self.speech_focus_spin.setSingleStep(0.05); self.dry_wet_spin = QDoubleSpinBox(); self.dry_wet_spin.setRange(0, 1); self.dry_wet_spin.setValue(1); self.dry_wet_spin.setDecimals(2); self.dry_wet_spin.setSingleStep(0.05); self.target_lufs_spin = QDoubleSpinBox(); self.target_lufs_spin.setRange(-24, -10); self.target_lufs_spin.setValue(-16); self.target_lufs_spin.setDecimals(1)
        self.denoise_label = QLabel(); self.highpass_label = QLabel(); self.lowpass_label = QLabel(); self.eq_label = QLabel(); self.volume_label = QLabel(); self.speech_focus_label = QLabel(); self.dry_wet_label = QLabel(); self.target_lufs_label = QLabel()
        labels = (self.denoise_label, self.highpass_label, self.lowpass_label, self.eq_label, self.volume_label, self.speech_focus_label, self.dry_wet_label, self.target_lufs_label)
        for label in labels: label.setObjectName("fieldLabel")
        fields = ((self.denoise_label, self.denoise_spin, 1, 0), (self.highpass_label, self.highpass_spin, 1, 2), (self.lowpass_label, self.lowpass_spin, 2, 0), (self.eq_label, self.eq_spin, 2, 2), (self.volume_label, self.volume_spin, 3, 0), (self.speech_focus_label, self.speech_focus_spin, 3, 2), (self.dry_wet_label, self.dry_wet_spin, 4, 0), (self.target_lufs_label, self.target_lufs_spin, 4, 2))
        for label, control, row, column in fields: form.addWidget(label, row, column); form.addWidget(control, row, column + 1)
        advanced_layout.addLayout(form)
        checks = QGridLayout(); checks.setHorizontalSpacing(18); self.hum_check = QCheckBox(); self.compressor_check = QCheckBox(); self.loudnorm_check = QCheckBox(); self.deesser_check = QCheckBox(); self.limiter_check = QCheckBox(); self.dereverb_check = QCheckBox(); checks.addWidget(self.hum_check, 0, 0); checks.addWidget(self.compressor_check, 0, 1); checks.addWidget(self.loudnorm_check, 1, 0); checks.addWidget(self.deesser_check, 1, 1); checks.addWidget(self.limiter_check, 2, 0); checks.addWidget(self.dereverb_check, 2, 1); advanced_layout.addLayout(checks)
        self._advanced_widgets = [self.engine_combo, self.denoise_spin, self.highpass_spin, self.lowpass_spin, self.eq_spin, self.volume_spin, self.speech_focus_spin, self.dry_wet_spin, self.target_lufs_spin, self.hum_check, self.compressor_check, self.loudnorm_check, self.deesser_check, self.limiter_check, self.dereverb_check]

        self.preview_group = QGroupBox(); preview_layout = QVBoxLayout(self.preview_group); preview_layout.setContentsMargins(14, 16, 14, 14); preview_layout.setSpacing(9)
        self.waveform = AudioWaveformWidget(); self.waveform.selectionChanged.connect(self._waveform_selection_changed); preview_layout.addWidget(self.waveform)
        self.waveform_hint = QLabel(); self.waveform_hint.setObjectName("sectionHint"); self.waveform_hint.setWordWrap(True); preview_layout.addWidget(self.waveform_hint)
        preview_row = QHBoxLayout(); self.preview_start_label = QLabel(); self.preview_start_label.setObjectName("fieldLabel"); self.preview_start_spin = QDoubleSpinBox(); self.preview_start_spin.setRange(0, 86400); self.preview_start_spin.setDecimals(1); self.preview_start_spin.setSingleStep(0.5); self.preview_duration_label = QLabel(); self.preview_duration_label.setObjectName("fieldLabel"); self.preview_duration_spin = QDoubleSpinBox(); self.preview_duration_spin.setRange(1, 60); self.preview_duration_spin.setValue(8); self.preview_duration_spin.setDecimals(1); self.preview_duration_spin.setSingleStep(0.5); self.preview_start_spin.valueChanged.connect(self._sync_preview_bounds); preview_row.addWidget(self.preview_start_label); preview_row.addWidget(self.preview_start_spin, 1); preview_row.addWidget(self.preview_duration_label); preview_row.addWidget(self.preview_duration_spin, 1); preview_layout.addLayout(preview_row)
        preview_buttons = QHBoxLayout(); self.preview_original_button = QPushButton(); self.preview_original_button.setObjectName("ghostButton"); self.preview_original_button.clicked.connect(lambda: self._start_preview("original")); self.preview_render_button = QPushButton(); self.preview_render_button.setObjectName("secondaryButton"); self.preview_render_button.clicked.connect(lambda: self._start_preview("enhanced")); self.preview_play_button = QPushButton(); self.preview_play_button.setObjectName("ghostButton"); self.preview_play_button.clicked.connect(self._toggle_preview); self.preview_stop_button = QPushButton(); self.preview_stop_button.setObjectName("ghostButton"); self.preview_stop_button.clicked.connect(self._stop_preview); self.preview_compare_button = QPushButton(); self.preview_compare_button.setObjectName("ghostButton"); self.preview_compare_button.clicked.connect(self._compare_previews); self.preview_original_button.setEnabled(False); self.preview_render_button.setEnabled(False); self.preview_play_button.setEnabled(False); self.preview_stop_button.setEnabled(False); self.preview_compare_button.setEnabled(False); preview_buttons.addWidget(self.preview_original_button); preview_buttons.addWidget(self.preview_render_button); preview_buttons.addWidget(self.preview_play_button); preview_buttons.addWidget(self.preview_stop_button); preview_buttons.addWidget(self.preview_compare_button); preview_buttons.addStretch(1); preview_layout.addLayout(preview_buttons)
        self.preview_slider = QSlider(Qt.Horizontal); self.preview_slider.setRange(0, 0); self.preview_slider.sliderMoved.connect(self.media_player.setPosition); preview_layout.addWidget(self.preview_slider)

        self.output_group = QGroupBox(); output_layout = QVBoxLayout(self.output_group); output_layout.setContentsMargins(14, 16, 14, 14); output_layout.setSpacing(8); self.output_hint = QLabel(); self.output_hint.setObjectName("sectionHint"); self.output_path_label = QLabel(); self.output_path_label.setObjectName("outputPath"); self.output_path_label.setWordWrap(True); output_layout.addWidget(self.output_hint); output_layout.addWidget(self.output_path_label)
        self.process_button = QPushButton(); self.process_button.setObjectName("primaryButton"); self.process_button.clicked.connect(self._start_processing); self.cancel_button = QPushButton(); self.cancel_button.setObjectName("cancelButton"); self.cancel_button.clicked.connect(self._cancel_processing); self.cancel_button.setEnabled(False); buttons = QHBoxLayout(); buttons.addStretch(1); buttons.addWidget(self.cancel_button); buttons.addWidget(self.process_button); output_layout.addLayout(buttons)
        self.progress_bar = QProgressBar(); self.progress_bar.setRange(0, 100); self.progress_bar.setTextVisible(False); self.status_label = QLabel(); self.status_label.setObjectName("statusLabel"); self.log_edit = QTextEdit(); self.log_edit.setReadOnly(True); self.log_edit.setMaximumHeight(120); self.log_edit.setVisible(False); self.log_label = QToolButton(); self.log_label.setObjectName("logToggle"); self.log_label.setCheckable(True); self.log_label.toggled.connect(lambda checked: self.log_edit.setVisible(checked))

        content = QWidget(); content.setObjectName("content"); content.setMinimumWidth(740); content.setMaximumWidth(1120); content_layout = QVBoxLayout(content); content_layout.setContentsMargins(0, 0, 0, 18); content_layout.setSpacing(12); content_layout.addWidget(self.file_group); content_layout.addWidget(self.processing_group); content_layout.addWidget(self.advanced_group); content_layout.addWidget(self.preview_group); content_layout.addWidget(self.output_group); content_layout.addWidget(self.progress_bar); content_layout.addWidget(self.status_label); content_layout.addWidget(self.log_label); content_layout.addWidget(self.log_edit)
        scroll = QScrollArea(); scroll.setFrameShape(QFrame.NoFrame); scroll.setWidgetResizable(True); container = QWidget(); container_layout = QHBoxLayout(container); container_layout.setContentsMargins(0, 0, 0, 0); container_layout.addWidget(content, 0, Qt.AlignHCenter | Qt.AlignTop); scroll.setWidget(container)
        page = QWidget(); page_layout = QVBoxLayout(page); page_layout.setContentsMargins(24, 20, 24, 14); page_layout.setSpacing(12); page_layout.addWidget(header); page_layout.addWidget(scroll, 1); self.setCentralWidget(page)

    def _restore_settings(self) -> None:
        index = self.language_combo.findData(self.language_code); self.language_combo.setCurrentIndex(index if index >= 0 else 1)
        preset_id = str(self.settings_store.value("preset", "speech")); preset_index = self.preset_combo.findData(preset_id); self.preset_combo.setCurrentIndex(preset_index if preset_index >= 0 else 1)
        self.custom_check.setChecked(self.settings_store.value("custom", False, type=bool))
        engine = str(self.settings_store.value("engine", "auto")); engine_index = self.engine_combo.findData(engine); self.engine_combo.setCurrentIndex(engine_index if engine_index >= 0 else 0)

    def _t(self, key: str) -> str:
        return TEXT[self.language_code].get(key, key)

    def retranslate_ui(self) -> None:
        self.setWindowTitle("FixSound"); self.title_label.setText(self._t("title")); self.subtitle_label.setText(self._t("subtitle")); self.language_label.setText(self._t("language")); self.file_group.setTitle(self._t("file")); self.file_label.setText(self._t("file")); self.browse_button.setText(self._t("browse")); self.drop_label.setText(self._t("drop")); self.drop_hint.setText(self._t("supported")); self.processing_group.setTitle(self._t("preset")); self.preset_label.setText(self._t("preset")); self.advanced_group.setTitle(self._t("advanced")); self.custom_check.setText(self._t("custom")); self.engine_label.setText(self._t("engine")); self.denoise_label.setText(self._t("denoise")); self.highpass_label.setText(self._t("highpass")); self.lowpass_label.setText(self._t("lowpass")); self.eq_label.setText(self._t("eq")); self.volume_label.setText(self._t("volume")); self.speech_focus_label.setText(self._t("speech_focus")); self.dry_wet_label.setText(self._t("dry_wet")); self.target_lufs_label.setText(self._t("target_lufs")); self.hum_check.setText(self._t("hum")); self.compressor_check.setText(self._t("compressor")); self.loudnorm_check.setText(self._t("loudnorm")); self.deesser_check.setText(self._t("deesser")); self.limiter_check.setText(self._t("limiter")); self.dereverb_check.setText(self._t("dereverb")); self.output_group.setTitle(self._t("output")); self.output_hint.setText(self._t("output_hint")); self.preview_group.setTitle(self._t("preview")); self.waveform_hint.setText(self._t("waveform_hint")); self.preview_start_label.setText(self._t("preview_start")); self.preview_duration_label.setText(self._t("preview_duration")); self.preview_original_button.setText(self._t("preview_original")); self.preview_render_button.setText(self._t("render_preview")); self.preview_play_button.setText(self._t("play_pause")); self.preview_stop_button.setText(self._t("stop")); self.preview_compare_button.setText(self._t("compare")); self.process_button.setText(self._t("improve")); self.cancel_button.setText(self._t("cancel")); self.status_label.setText(self._t("ready")); self.log_label.setText(self._t("log")); self.analysis_label.setText(self._t("no_info"))
        for index, preset in enumerate(PRESETS): self.preset_combo.setItemText(index, self._preset_display_name(preset.id))
        self.engine_combo.setItemText(0, self._t("engine_auto")); self.engine_combo.setItemText(1, self._t("engine_professional")); self.engine_combo.setItemText(2, self._t("engine_fast")); self._preset_changed(self.preset_combo.currentIndex()); self._refresh_output_label(); self._update_info_label(); self._update_analysis_label(); self._sync_preview_bounds(); self._refresh_engine_status()

    def _preset_display_name(self, preset_id: str) -> str:
        return PRESET_AR_NAMES[preset_id] if self.language_code == "ar" else get_preset(preset_id).name

    def _preset_description(self, preset_id: str) -> str:
        return PRESET_AR_DESC[preset_id] if self.language_code == "ar" else get_preset(preset_id).description

    def _language_changed(self, _index: int) -> None:
        self.language_code = str(self.language_combo.currentData() or "en"); self.settings_store.setValue("language", self.language_code); self.setLayoutDirection(Qt.RightToLeft if self.language_code == "ar" else Qt.LeftToRight); self.retranslate_ui()

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, self._t("select_title"), "", self._t("select_filter"))
        if path: self._select_file(Path(path))

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls() and any(url.isLocalFile() for url in event.mimeData().urls()): event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        for url in event.mimeData().urls():
            if url.isLocalFile(): self._select_file(Path(url.toLocalFile())); event.acceptProposedAction(); return

    def _select_file(self, path: Path) -> None:
        self._stop_preview(delete=True); self._stop_analysis(); self.selected_path = path; self.selected_info = None; self.audio_analysis = None; self.waveform.set_original(None); self.waveform.set_enhanced(None); self.file_edit.setText(str(path)); self.status_label.setText(self._t("analyzing")); self.process_button.setEnabled(False); self._append_log(f"Analyzing: {path}")
        try:
            self.selected_info = media_info(path); self.status_label.setText(self._t("analysis_pending")); self._append_log("Media analysis completed."); self.preview_original_button.setEnabled(True); self.preview_render_button.setEnabled(True); self._start_analysis()
        except ProcessingError as exc:
            self.status_label.setText(str(exc)); QMessageBox.warning(self, self._t("error"), str(exc)); self.preview_original_button.setEnabled(False); self.preview_render_button.setEnabled(False)
        self._refresh_output_label(); self._update_info_label(); self._sync_preview_bounds()

    def _start_analysis(self) -> None:
        if not self.selected_path: return
        self._stop_analysis(); self.analysis_cancel_event = threading.Event(); self.analysis_thread = QThread(self); self.analysis_worker = AnalysisWorker(self.selected_path, self.analysis_cancel_event); self.analysis_worker.moveToThread(self.analysis_thread); self.analysis_worker.finished.connect(self._analysis_finished); self.analysis_worker.failed.connect(self._analysis_failed); self.analysis_worker.finished.connect(self.analysis_thread.quit); self.analysis_worker.failed.connect(self.analysis_thread.quit); self.analysis_worker.finished.connect(self.analysis_worker.deleteLater); self.analysis_worker.failed.connect(self.analysis_worker.deleteLater); self.analysis_thread.finished.connect(self._analysis_thread_finished); self.analysis_thread.started.connect(self.analysis_worker.run); self.analysis_thread.start()

    @Slot(object)
    def _analysis_finished(self, analysis: AudioAnalysis) -> None:
        self.audio_analysis = analysis; self.waveform.set_original(analysis.waveform); self.process_button.setEnabled(True); self.status_label.setText(self._t("ready")); self._update_analysis_label(); self._append_log("Audio diagnosis completed.")

    @Slot(str)
    def _analysis_failed(self, detail: str) -> None:
        self.status_label.setText(self._t("analysis_failed").format(detail=detail)); self._update_analysis_label(); self.process_button.setEnabled(bool(self.selected_info)); self._append_log(detail)

    def _stop_analysis(self) -> None:
        if self.analysis_cancel_event: self.analysis_cancel_event.set()

    def _analysis_thread_finished(self) -> None:
        if self.analysis_thread: self.analysis_thread.deleteLater()
        self.analysis_thread = None; self.analysis_worker = None; self.analysis_cancel_event = None
        if self._close_after_analysis: self._close_after_analysis = False; self.close()

    def _update_info_label(self) -> None:
        if not self.selected_info: self.info_label.setText(self._t("no_info")); return
        info = self.selected_info; size = f"{info.width}\u00d7{info.height}" if info.width and info.height else "video"; audio = info.audio_codec or "audio"; self.info_label.setText(self._t("video_info").format(size=size, duration=info.duration_text, audio=audio, rate=info.sample_rate or "?"))

    def _update_analysis_label(self) -> None:
        if not self.audio_analysis:
            if self.selected_info: self.analysis_label.setText(self._t("analysis_pending"))
            else: self.analysis_label.setText(self._t("no_info"))
            return
        analysis = self.audio_analysis; noise = f"{analysis.noise_floor_dbfs:.1f} dBFS" if analysis.noise_floor_dbfs is not None else self._t("unknown"); speech = f"{analysis.speech_activity * 100:.0f}"; lufs = f"{analysis.integrated_lufs:.1f}" if analysis.integrated_lufs is not None else self._t("unknown"); peak = f"{analysis.true_peak_dbfs:.1f} dBFS" if analysis.true_peak_dbfs is not None else self._t("unknown"); hum = f"{analysis.hum_frequency} Hz" if analysis.hum_frequency else self._t("no"); clipping = self._t("yes") if analysis.clipping else self._t("no"); self.analysis_label.setText(f"{self._t('analysis')}: " + self._t("analysis_report").format(noise=noise, speech=speech, lufs=lufs, peak=peak, hum=hum, clipping=clipping))

    def _refresh_engine_status(self) -> None:
        status = DeepFilterEngine().diagnostics(); self.engine_status_label.setText((self._t("engine_ready") if status.available else self._t("engine_missing")) + (f" ({status.version})" if status.available else "")); self.engine_status_label.setProperty("available", status.available); self.engine_status_label.style().unpolish(self.engine_status_label); self.engine_status_label.style().polish(self.engine_status_label)

    def _sync_preview_bounds(self) -> None:
        if not self.selected_info:
            self.preview_start_spin.setMaximum(86400); return
        duration = max(0.0, self.selected_info.duration); self.preview_start_spin.setMaximum(duration); available = max(1.0, min(60.0, duration - self.preview_start_spin.value())); self.preview_duration_spin.setMaximum(available)
        if self.preview_duration_spin.value() > available: self.preview_duration_spin.setValue(available)
        self.waveform.set_selection(self.preview_start_spin.value(), self.preview_duration_spin.value())

    def _waveform_selection_changed(self, start: float, duration: float) -> None:
        self.preview_start_spin.blockSignals(True); self.preview_duration_spin.blockSignals(True); self.preview_start_spin.setValue(start); self.preview_duration_spin.setValue(duration); self.preview_start_spin.blockSignals(False); self.preview_duration_spin.blockSignals(False); self._invalidate_preview_outputs(); self._sync_preview_bounds()

    def _invalidate_preview_outputs(self) -> None:
        self._stop_preview(delete=True)

    def _start_preview(self, kind: str) -> None:
        if not self.selected_path or not self.selected_info: QMessageBox.information(self, self._t("error"), self._t("choose_file")); return
        if self.preview_thread and self.preview_thread.isRunning(): return
        try: settings = self._settings_for_job(); settings.validate()
        except ValueError as exc: QMessageBox.warning(self, self._t("error"), f"{self._t('invalid')}\n{exc}"); return
        if kind == "original": self._delete_preview("original")
        else: self._delete_preview("enhanced")
        request = PreviewRequest(self.selected_path, self.preview_start_spin.value(), self.preview_duration_spin.value(), settings, kind); self.preview_cancel_event = threading.Event(); self.preview_thread = QThread(self); self.preview_worker = PreviewWorker(request, self.preview_cancel_event); self.preview_worker.moveToThread(self.preview_thread); self.preview_worker.finished.connect(self._preview_finished); self.preview_worker.failed.connect(self._preview_failed); self.preview_worker.finished.connect(self.preview_thread.quit); self.preview_worker.failed.connect(self.preview_thread.quit); self.preview_worker.finished.connect(self.preview_worker.deleteLater); self.preview_worker.failed.connect(self.preview_worker.deleteLater); self.preview_thread.finished.connect(self._preview_thread_finished); self.preview_thread.started.connect(self.preview_worker.run); self.preview_original_button.setEnabled(False); self.preview_render_button.setEnabled(False); self.preview_play_button.setEnabled(False); self.preview_compare_button.setEnabled(False); self.status_label.setText(self._t("previewing")); self._append_log(f"Rendering {kind} preview."); self.preview_thread.start()

    @Slot(str, str)
    def _preview_finished(self, path: str, kind: str) -> None:
        preview_path = Path(path)
        if kind == "original": self.original_preview_path = preview_path
        else:
            self.enhanced_preview_path = preview_path
            try: self.waveform.set_enhanced(cached_waveform(preview_path, points=600), self.preview_start_spin.value())
            except Exception: self.waveform.set_enhanced(None)
        self.current_preview_kind = kind; self.media_player.setSource(QUrl.fromLocalFile(path)); self.media_player.play(); self.preview_play_button.setEnabled(True); self.preview_stop_button.setEnabled(True); self.preview_compare_button.setEnabled(bool(self.original_preview_path and self.enhanced_preview_path)); self.status_label.setText(self._t("preview_ready")); self._append_log(f"Preview ready: {path}")

    @Slot(str, str)
    def _preview_failed(self, detail: str, _kind: str) -> None:
        self.status_label.setText(self._t("preview_error")); self._append_log(detail); QMessageBox.warning(self, self._t("preview_error"), detail)

    def _preview_thread_finished(self) -> None:
        self.preview_original_button.setEnabled(bool(self.selected_info)); self.preview_render_button.setEnabled(bool(self.selected_info));
        if self.preview_thread: self.preview_thread.deleteLater()
        self.preview_thread = None; self.preview_worker = None; self.preview_cancel_event = None
        if self._close_after_preview: self._close_after_preview = False; self.close()

    def _toggle_preview(self) -> None:
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState: self.media_player.pause()
        else: self.media_player.play()

    def _compare_previews(self) -> None:
        target = self.original_preview_path if self.current_preview_kind == "enhanced" else self.enhanced_preview_path
        if not target or not target.is_file(): return
        self.current_preview_kind = "original" if self.current_preview_kind == "enhanced" else "enhanced"; self.media_player.setSource(QUrl.fromLocalFile(str(target))); self.media_player.play()

    def _delete_preview(self, kind: str) -> None:
        path = self.original_preview_path if kind == "original" else self.enhanced_preview_path; remove_preview(path)
        if kind == "original": self.original_preview_path = None
        else: self.enhanced_preview_path = None; self.waveform.set_enhanced(None)

    def _stop_preview(self, delete: bool = False) -> None:
        if self.preview_cancel_event: self.preview_cancel_event.set()
        self.media_player.stop(); self.preview_slider.setValue(0)
        if delete: self._delete_preview("original"); self._delete_preview("enhanced"); self.preview_play_button.setEnabled(False); self.preview_stop_button.setEnabled(False); self.preview_compare_button.setEnabled(False); self.media_player.setSource(QUrl())

    def _preview_position_changed(self, position: int) -> None:
        if not self.preview_slider.isSliderDown(): self.preview_slider.setValue(position)

    def _preview_duration_changed(self, duration: int) -> None:
        self.preview_slider.setRange(0, max(0, duration))

    def _refresh_output_label(self) -> None:
        self.output_path_label.setText(str(output_path_for(self.selected_path)) if self.selected_path else self._t("no_info"))

    def _preset_changed(self, index: int) -> None:
        if index < 0: return
        preset = get_preset(str(self.preset_combo.itemData(index))); self.preset_description.setText(self._preset_description(preset.id)); self._set_controls(preset.settings); self.settings_store.setValue("preset", preset.id)

    def _set_controls(self, settings: AudioSettings) -> None:
        values = ((self.denoise_spin, settings.denoise), (self.highpass_spin, settings.highpass_hz), (self.lowpass_spin, settings.lowpass_hz), (self.eq_spin, settings.equalizer_gain_db), (self.volume_spin, settings.volume), (self.speech_focus_spin, settings.speech_focus), (self.dry_wet_spin, settings.dry_wet), (self.target_lufs_spin, settings.target_lufs))
        for control, value in values: control.blockSignals(True); control.setValue(value); control.blockSignals(False)
        engine_index = self.engine_combo.findData(settings.engine); self.engine_combo.blockSignals(True); self.engine_combo.setCurrentIndex(engine_index if engine_index >= 0 else 0); self.engine_combo.blockSignals(False)
        checks = ((self.hum_check, settings.hum_removal), (self.compressor_check, settings.compressor), (self.loudnorm_check, settings.loudnorm), (self.deesser_check, settings.deesser), (self.limiter_check, settings.limiter), (self.dereverb_check, settings.dereverb))
        for control, value in checks: control.blockSignals(True); control.setChecked(value); control.blockSignals(False)

    def _custom_toggled(self, enabled: bool) -> None:
        for widget in self._advanced_widgets: widget.setEnabled(enabled)
        self.settings_store.setValue("custom", enabled)

    def _settings_from_controls(self) -> AudioSettings:
        return AudioSettings(denoise=self.denoise_spin.value(), hum_removal=self.hum_check.isChecked(), highpass_hz=int(self.highpass_spin.value()), lowpass_hz=int(self.lowpass_spin.value()), equalizer_gain_db=self.eq_spin.value(), compressor=self.compressor_check.isChecked(), loudnorm=self.loudnorm_check.isChecked(), deesser=self.deesser_check.isChecked(), volume=self.volume_spin.value(), engine=str(self.engine_combo.currentData() or "auto"), noise_strength=min(1.0, self.denoise_spin.value() / 32.0), speech_focus=self.speech_focus_spin.value(), dereverb=self.dereverb_check.isChecked(), compressor_amount=0.55, limiter=self.limiter_check.isChecked(), target_lufs=self.target_lufs_spin.value(), dry_wet=self.dry_wet_spin.value())

    def _settings_for_job(self) -> AudioSettings:
        settings = self._settings_from_controls() if self.custom_check.isChecked() else get_preset(str(self.preset_combo.currentData())).settings; self.settings_store.setValue("engine", settings.engine); return settings

    def _start_processing(self) -> None:
        if not self.selected_path or not self.selected_info: QMessageBox.information(self, self._t("error"), self._t("choose_file")); return
        try: settings = self._settings_for_job(); settings.validate()
        except ValueError as exc: QMessageBox.warning(self, self._t("error"), f"{self._t('invalid')}\n{exc}"); return
        self.cancel_event = threading.Event(); self.thread = QThread(self); self.worker = ProcessingWorker(self.selected_path, settings, self.cancel_event); self.worker.moveToThread(self.thread); self.worker.progress.connect(self.progress_bar.setValue); self.worker.message.connect(self._append_log); self.worker.finished.connect(self._processing_finished); self.worker.failed.connect(self._processing_failed); self.worker.finished.connect(self.thread.quit); self.worker.failed.connect(self.thread.quit); self.worker.finished.connect(self.worker.deleteLater); self.worker.failed.connect(self.worker.deleteLater); self.thread.finished.connect(self._thread_finished); self.thread.started.connect(self.worker.run); self.process_button.setEnabled(False); self.cancel_button.setEnabled(True); self.progress_bar.setValue(0); self.status_label.setText(self._t("stage_extract")); self._append_log("Processing started."); self.thread.start()

    def _cancel_processing(self) -> None:
        if self.cancel_event: self.cancel_event.set(); self.status_label.setText(self._t("cancel")); self._append_log("Cancellation requested."); self.cancel_button.setEnabled(False)

    @Slot(object)
    def _processing_finished(self, result: ProcessingResult) -> None:
        self.progress_bar.setValue(100); engine = self._t("engine_professional") if result.engine == "deepfilter" else self._t("engine_fast"); self.status_label.setText(self._t("success").format(engine=engine, path=result.output_path)); self._append_log(f"Created: {result.output_path}");
        if result.warning: self._append_log(result.warning)

    @Slot(str, bool)
    def _processing_failed(self, detail: str, cancelled: bool) -> None:
        self.status_label.setText(self._t("cancelled") if cancelled else detail); self._append_log(detail)
        if not cancelled: QMessageBox.critical(self, self._t("error"), detail)

    def _thread_finished(self) -> None:
        self.process_button.setEnabled(bool(self.selected_info)); self.cancel_button.setEnabled(False); self.thread.deleteLater() if self.thread else None; self.thread = None; self.worker = None; self.cancel_event = None

    def _append_log(self, text: str) -> None:
        self.log_edit.append(text)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.thread and self.thread.isRunning(): self._cancel_processing(); event.ignore(); return
        if self.analysis_thread and self.analysis_thread.isRunning(): self._close_after_analysis = True; self._stop_analysis(); event.ignore(); return
        if self.preview_thread and self.preview_thread.isRunning(): self._close_after_preview = True; self._stop_preview(delete=False); event.ignore(); return
        self._stop_preview(delete=True); self.settings_store.setValue("language", self.language_code); event.accept()
