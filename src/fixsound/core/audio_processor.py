from __future__ import annotations

import os
import shutil
import tempfile
import threading
import uuid
from pathlib import Path

from .engines import EngineError, EngineUnavailable, resolve_engine
from .ffmpeg import binaries
from .loudness import LoudnessStats, measure_loudness
from .filters import build_filter_chain, build_loudness_chain, build_post_filter_chain, build_pre_loudness_chain
from .media import AudioExportRequest, AudioProcessingResult, MediaError, default_audio_output_path, inspect_media
from .models import AudioSettings
from .processor import ProcessingCancelled, ProcessingError, ProgressCallback, MessageCallback, _run_ffmpeg


def _time_options(start_seconds: float | None, duration_seconds: float | None) -> list[str]:
    options: list[str] = []
    if start_seconds is not None:
        options.extend(["-ss", f"{max(0.0, start_seconds):.3f}"])
    if duration_seconds is not None:
        options.extend(["-t", f"{max(0.01, duration_seconds):.3f}"])
    return options


def build_audio_export_command(request: AudioExportRequest, temporary_output: Path) -> list[str]:
    request.validate()
    ffmpeg, _ = binaries()
    command = [str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-progress", "pipe:1"]
    command.extend(_time_options(request.start_seconds, request.duration_seconds))
    command.extend(["-i", str(request.source_path), "-map", "0:a:0", "-vn", "-ar", "48000"])
    if request.settings.channel_mode == "mono":
        command.extend(["-ac", "1"])
    command.extend(["-af", build_filter_chain(request.settings) if request.enhance else "anull"])
    if request.audio_format == "wav":
        command.extend(["-c:a", "pcm_s24le", "-f", "wav"])
    else:
        command.extend(["-c:a", "libmp3lame", "-b:a", "320k", "-f", "mp3"])
    command.append(str(temporary_output))
    return command


def build_audio_extract_command(
    source_path: Path,
    output_path: Path,
    settings: AudioSettings,
    start_seconds: float | None = None,
    duration_seconds: float | None = None,
) -> list[str]:
    ffmpeg, _ = binaries()
    command = [str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-progress", "pipe:1"]
    command.extend(_time_options(start_seconds, duration_seconds))
    command.extend(["-i", str(source_path), "-map", "0:a:0", "-vn", "-ar", "48000"])
    if settings.channel_mode == "mono":
        command.extend(["-ac", "1"])
    command.extend(["-c:a", "pcm_s16le", "-f", "wav", str(output_path)])
    return command


def build_audio_post_command(input_wav: Path, temporary_output: Path, settings: AudioSettings, audio_format: str, loudness_stats: LoudnessStats | None = None, loudness_only: bool = False) -> list[str]:
    ffmpeg, _ = binaries()
    command = [
        str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-progress", "pipe:1",
        "-i", str(input_wav), "-af", build_loudness_chain(settings, loudness_stats) if loudness_only else build_post_filter_chain(settings, loudness_stats=loudness_stats), "-ar", "48000",
    ]
    if settings.channel_mode == "mono":
        command.extend(["-ac", "1"])
    if audio_format == "wav":
        command.extend(["-c:a", "pcm_s24le", "-f", "wav"])
    elif audio_format == "mp3":
        command.extend(["-c:a", "libmp3lame", "-b:a", "320k", "-f", "mp3"])
    else:
        raise ProcessingError("Audio output must be WAV or MP3.")
    command.append(str(temporary_output))
    return command


class AudioProcessor:
    def process(
        self,
        request: AudioExportRequest,
        progress: ProgressCallback | None = None,
        message: MessageCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> AudioProcessingResult:
        request.validate()
        cancel_event = cancel_event or threading.Event()
        asset = inspect_media(request.source_path)
        output_path = request.output_path or default_audio_output_path(request.source_path, request.audio_format)
        if output_path.resolve() == request.source_path.resolve():
            raise MediaError("The original file cannot be overwritten.")
        if request.output_path is not None and output_path.exists():
            raise MediaError("The selected output file already exists.")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_output = output_path.with_name(f".{output_path.stem}.tmp-{uuid.uuid4().hex}{output_path.suffix}")
        if shutil.disk_usage(output_path.parent).free < 25 * 1024 * 1024:
            raise ProcessingError("There is not enough free disk space to create the output.")
        warning: str | None = None
        engine_name = "ffmpeg"
        try:
            engine, warning = resolve_engine(request.settings) if request.enhance else (None, None)
            if warning and message:
                message(warning)
            if not request.enhance or engine is None or engine.name == "ffmpeg":
                if message:
                    message("Exporting audio with the fast speech filters...")
                _run_ffmpeg(
                    build_audio_export_command(request, temporary_output),
                    request.duration_seconds or asset.info.duration,
                    progress, message, cancel_event, 0.0, 1.0,
                )
            else:
                engine_name = engine.name
                self._process_professional(request, temporary_output, asset.info.duration, engine, progress, message, cancel_event)
            if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
                raise ProcessingError("Audio processing completed without creating an output file.")
            os.replace(temporary_output, output_path)
            return AudioProcessingResult(request.source_path, output_path, request.duration_seconds or asset.info.duration, engine_name, "audio", request.audio_format, warning)
        except (EngineError, EngineUnavailable) as exc:
            if cancel_event.is_set():
                raise ProcessingCancelled("Processing cancelled.") from exc
            if request.settings.engine == "deepfilter":
                raise ProcessingError(str(exc)) from exc
            warning = f"Professional engine failed; fast FFmpeg fallback used: {exc}"
            if message:
                message(warning)
            _run_ffmpeg(
                build_audio_export_command(request, temporary_output),
                request.duration_seconds or asset.info.duration,
                progress, message, cancel_event, 0.0, 1.0,
            )
            if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
                raise ProcessingError("Audio fallback completed without creating an output file.")
            os.replace(temporary_output, output_path)
            return AudioProcessingResult(request.source_path, output_path, request.duration_seconds or asset.info.duration, "ffmpeg", "audio", request.audio_format, warning)
        except MediaError:
            raise
        finally:
            if temporary_output.exists():
                try:
                    temporary_output.unlink()
                except OSError:
                    pass

    @staticmethod
    def _build_pre_loudness_command(input_wav: Path, output_wav: Path, settings: AudioSettings) -> list[str]:
        ffmpeg, _ = binaries()
        return [
            str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-progress", "pipe:1",
            "-i", str(input_wav), "-af", build_pre_loudness_chain(settings),
            "-ar", "48000", "-c:a", "pcm_s16le", "-f", "wav", str(output_wav),
        ]

    def _process_professional(self, request: AudioExportRequest, temporary_output: Path, duration: float, engine: object, progress: ProgressCallback | None, message: MessageCallback | None, cancel_event: threading.Event) -> None:
        workdir = Path(tempfile.mkdtemp(prefix="fixsound-audio-job-"))
        input_wav = workdir / "input.wav"
        enhanced_dir = workdir / "enhanced"
        processed_wav = workdir / "processed.wav"
        try:
            if message:
                message("Extracting audio at 48 kHz...")
            _run_ffmpeg(
                build_audio_extract_command(request.source_path, input_wav, request.settings, request.start_seconds, request.duration_seconds),
                request.duration_seconds or duration,
                progress, message, cancel_event, 0.0, 0.2,
            )
            enhanced = engine.process_audio(  # type: ignore[attr-defined]
                input_wav,
                enhanced_dir,
                request.settings,
                progress=lambda value: progress(0.2 + (0.5 * value)) if progress else None,
                message=message,
                cancel_event=cancel_event,
            )
            if cancel_event.is_set():
                raise ProcessingCancelled("Processing cancelled.")
            if message:
                message("Applying voiceover filters and encoding the output...")
            if request.settings.two_pass_loudnorm and request.settings.loudnorm:
                pre_loudness = workdir / "pre-loudness.wav"
                _run_ffmpeg(
                    self._build_pre_loudness_command(enhanced, pre_loudness, request.settings),
                    request.duration_seconds or duration,
                    progress, message, cancel_event, 0.7, 0.78,
                )
                stats = measure_loudness(
                    pre_loudness,
                    request.settings.target_lufs,
                    request.settings.true_peak_dbtp,
                    request.settings.loudness_lra,
                    cancel_event,
                )
                _run_ffmpeg(
                    build_audio_post_command(pre_loudness, temporary_output, request.settings, request.audio_format, stats, loudness_only=True),
                    request.duration_seconds or duration,
                    progress, message, cancel_event, 0.78, 1.0,
                )
            else:
                _run_ffmpeg(
                    build_audio_post_command(enhanced, temporary_output, request.settings, request.audio_format),
                    request.duration_seconds or duration,
                    progress, message, cancel_event, 0.7, 1.0,
                )
        finally:
            shutil.rmtree(workdir, ignore_errors=True)


class MediaProcessor:
    """Dispatch one-track audio exports and preserve the existing video processor."""

    def __init__(self) -> None:
        from .processor import VideoProcessor

        self.audio = AudioProcessor()
        self.video = VideoProcessor()

    def export(self, request: AudioExportRequest, progress: ProgressCallback | None = None, message: MessageCallback | None = None, cancel_event: threading.Event | None = None):
        request.validate()
        if request.output_kind == "audio":
            return self.audio.process(request, progress, message, cancel_event)
        if request.start_seconds is not None or request.duration_seconds is not None:
            raise MediaError("Video export currently uses the full source duration.")
        result = self.video.process(request.source_path, request.settings, progress, message, cancel_event)
        output_path = result.output_path
        if request.output_path is not None and request.output_path.resolve() != result.output_path.resolve():
            if request.output_path.exists():
                raise MediaError("The selected output file already exists.")
            request.output_path.parent.mkdir(parents=True, exist_ok=True)
            os.replace(result.output_path, request.output_path)
            output_path = request.output_path
        return AudioProcessingResult(
            request.source_path,
            output_path,
            result.duration,
            result.engine,
            "video",
            "mp4",
            result.warning,
        )
