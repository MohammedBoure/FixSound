from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QSettings, QThread, Qt, QObject, Signal, Slot
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..core.ffmpeg import DependencyError
from ..core.models import AudioSettings, MediaInfo
from ..core.presets import PRESETS, get_preset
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
        self._build_ui()
        self._restore_settings()
        self.retranslate_ui()
        self.setAcceptDrops(True)
        self.setStyleSheet(APP_STYLESHEET)

    def _build_ui(self) -> None:
        self.setMinimumSize(760, 700)
        self.resize(860, 780)
        self.title_label = QLabel(); self.title_label.setObjectName("title")
        self.subtitle_label = QLabel(); self.subtitle_label.setObjectName("subtitle")
        title_layout = QVBoxLayout(); title_layout.addWidget(self.title_label); title_layout.addWidget(self.subtitle_label)
        self.language_label = QLabel(); self.language_combo = QComboBox()
        self.language_combo.addItem("English", "en"); self.language_combo.addItem("العربية", "ar")
        self.language_combo.currentIndexChanged.connect(self._language_changed)
        language_layout = QHBoxLayout(); language_layout.addWidget(self.language_label); language_layout.addWidget(self.language_combo)
        header = QHBoxLayout(); header.addLayout(title_layout); header.addStretch(); header.addLayout(language_layout)

        self.file_group = QGroupBox(); file_layout = QVBoxLayout(self.file_group)
        file_row = QHBoxLayout(); self.file_label = QLabel(); self.file_edit = QLineEdit(); self.file_edit.setReadOnly(True)
        self.browse_button = QPushButton(); self.browse_button.clicked.connect(self._browse)
        file_row.addWidget(self.file_label); file_row.addWidget(self.file_edit, 1); file_row.addWidget(self.browse_button); file_layout.addLayout(file_row)
        self.drop_frame = QFrame(); self.drop_frame.setObjectName("dropFrame"); drop_layout = QVBoxLayout(self.drop_frame)
        self.drop_label = QLabel(); self.drop_label.setAlignment(Qt.AlignCenter); self.drop_label.setMinimumHeight(72); drop_layout.addWidget(self.drop_label)
        file_layout.addWidget(self.drop_frame); self.info_label = QLabel(); self.info_label.setWordWrap(True); file_layout.addWidget(self.info_label)

        self.processing_group = QGroupBox(); processing_layout = QVBoxLayout(self.processing_group)
        preset_row = QHBoxLayout(); self.preset_label = QLabel(); self.preset_combo = QComboBox()
        for preset in PRESETS: self.preset_combo.addItem(preset.name, preset.id)
        self.preset_combo.currentIndexChanged.connect(self._preset_changed)
        preset_row.addWidget(self.preset_label); preset_row.addWidget(self.preset_combo, 1); processing_layout.addLayout(preset_row)
        self.preset_description = QLabel(); self.preset_description.setWordWrap(True); processing_layout.addWidget(self.preset_description)

        self.advanced_group = QGroupBox(); advanced_layout = QVBoxLayout(self.advanced_group)
        self.custom_check = QCheckBox(); self.custom_check.toggled.connect(self._custom_toggled); advanced_layout.addWidget(self.custom_check)
        form = QFormLayout()
        self.denoise_spin = QDoubleSpinBox(); self.denoise_spin.setRange(0, 40); self.denoise_spin.setDecimals(1)
        self.highpass_spin = QSpinBox(); self.highpass_spin.setRange(0, 1000)
        self.lowpass_spin = QSpinBox(); self.lowpass_spin.setRange(0, 20000)
        self.eq_spin = QDoubleSpinBox(); self.eq_spin.setRange(-12, 12); self.eq_spin.setDecimals(1)
        self.volume_spin = QDoubleSpinBox(); self.volume_spin.setRange(0.25, 4); self.volume_spin.setDecimals(2); self.volume_spin.setSingleStep(0.05)
        self.denoise_label = QLabel(); self.highpass_label = QLabel(); self.lowpass_label = QLabel(); self.eq_label = QLabel(); self.volume_label = QLabel()
        form.addRow(self.denoise_label, self.denoise_spin); form.addRow(self.highpass_label, self.highpass_spin); form.addRow(self.lowpass_label, self.lowpass_spin); form.addRow(self.eq_label, self.eq_spin); form.addRow(self.volume_label, self.volume_spin)
        advanced_layout.addLayout(form)
        self.hum_check = QCheckBox(); self.compressor_check = QCheckBox(); self.loudnorm_check = QCheckBox(); self.deesser_check = QCheckBox()
        advanced_layout.addWidget(self.hum_check); advanced_layout.addWidget(self.compressor_check); advanced_layout.addWidget(self.loudnorm_check); advanced_layout.addWidget(self.deesser_check)
        self._advanced_widgets = [self.denoise_spin, self.highpass_spin, self.lowpass_spin, self.eq_spin, self.volume_spin, self.hum_check, self.compressor_check, self.loudnorm_check, self.deesser_check]

        self.output_group = QGroupBox(); output_layout = QVBoxLayout(self.output_group)
        self.output_hint = QLabel(); self.output_path_label = QLabel(); self.output_path_label.setWordWrap(True)
        output_layout.addWidget(self.output_hint); output_layout.addWidget(self.output_path_label)
        buttons = QHBoxLayout(); self.process_button = QPushButton(); self.process_button.clicked.connect(self._start_processing)
        self.cancel_button = QPushButton(); self.cancel_button.setObjectName("cancelButton"); self.cancel_button.clicked.connect(self._cancel_processing); self.cancel_button.setEnabled(False)
        buttons.addStretch(); buttons.addWidget(self.cancel_button); buttons.addWidget(self.process_button)
        self.progress_bar = QProgressBar(); self.progress_bar.setRange(0, 100)
        self.status_label = QLabel(); self.log_label = QLabel(); self.log_label.setObjectName("subtitle")
        self.log_edit = QTextEdit(); self.log_edit.setReadOnly(True); self.log_edit.setMaximumHeight(105)

        root = QWidget(); layout = QVBoxLayout(root); layout.setContentsMargins(26, 22, 26, 22)
        layout.addLayout(header); layout.addSpacing(10); layout.addWidget(self.file_group); layout.addWidget(self.processing_group); layout.addWidget(self.advanced_group); layout.addWidget(self.output_group); layout.addWidget(self.progress_bar); layout.addWidget(self.status_label); layout.addLayout(buttons); layout.addWidget(self.log_label); layout.addWidget(self.log_edit)
        self.setCentralWidget(root)

    def _restore_settings(self) -> None:
        index = self.language_combo.findData(self.language_code); self.language_combo.setCurrentIndex(index if index >= 0 else 1)
        preset_id = str(self.settings_store.value("preset", "speech")); preset_index = self.preset_combo.findData(preset_id); self.preset_combo.setCurrentIndex(preset_index if preset_index >= 0 else 1)
        self.custom_check.setChecked(self.settings_store.value("custom", False, type=bool))

    def _t(self, key: str) -> str:
        return TEXT[self.language_code].get(key, key)

    def retranslate_ui(self) -> None:
        self.setWindowTitle("FixSound"); self.title_label.setText(self._t("title")); self.subtitle_label.setText(self._t("subtitle")); self.language_label.setText(self._t("language"))
        self.file_group.setTitle(self._t("file")); self.file_label.setText(self._t("file")); self.browse_button.setText(self._t("browse")); self.drop_label.setText(self._t("drop"))
        self.processing_group.setTitle(self._t("preset")); self.preset_label.setText(self._t("preset")); self.advanced_group.setTitle(self._t("advanced")); self.custom_check.setText(self._t("custom"))
        self.denoise_label.setText(self._t("denoise")); self.highpass_label.setText(self._t("highpass")); self.lowpass_label.setText(self._t("lowpass")); self.eq_label.setText(self._t("eq")); self.volume_label.setText(self._t("volume"))
        self.hum_check.setText(self._t("hum")); self.compressor_check.setText(self._t("compressor")); self.loudnorm_check.setText(self._t("loudnorm")); self.deesser_check.setText(self._t("deesser"))
        self.output_group.setTitle(self._t("output")); self.output_hint.setText(self._t("output_hint")); self.process_button.setText(self._t("improve")); self.cancel_button.setText(self._t("cancel")); self.status_label.setText(self._t("ready")); self.log_label.setText(self._t("log"))
        for index, preset in enumerate(PRESETS): self.preset_combo.setItemText(index, self._preset_display_name(preset.id))
        self._preset_changed(self.preset_combo.currentIndex()); self._refresh_output_label(); self._update_info_label()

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
        self.selected_path = path; self.selected_info = None; self.file_edit.setText(str(path)); self.status_label.setText(self._t("analyzing")); self._append_log(f"Analyzing: {path}")
        try:
            self.selected_info = media_info(path); self.status_label.setText(self._t("ready")); self._append_log("Media analysis completed.")
        except DependencyError:
            self.status_label.setText(self._t("missing_engine")); QMessageBox.critical(self, self._t("error"), self._t("missing_engine"))
        except ProcessingError as exc:
            self.status_label.setText(str(exc)); QMessageBox.warning(self, self._t("error"), str(exc))
        self._refresh_output_label(); self._update_info_label()

    def _update_info_label(self) -> None:
        if not self.selected_info: self.info_label.setText(self._t("no_info")); return
        info = self.selected_info; size = f"{info.width}×{info.height}" if info.width and info.height else "video"; audio = info.audio_codec or "audio"
        self.info_label.setText(self._t("video_info").format(size=size, duration=info.duration_text, audio=audio, rate=info.sample_rate or "?"))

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
        self.settings_store.setValue("language", self.language_code); event.accept()

