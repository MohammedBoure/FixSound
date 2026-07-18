from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .engines import EngineError, EngineUnavailable, resolve_engine
from .ffmpeg import _creation_flags, binaries, probe_media
from .filters import build_filter_chain, build_post_filter_chain
from .models import AudioSettings, MediaInfo


class ProcessingError(RuntimeError):
    """Raised when FFmpeg or a speech engine cannot create valid output."""


class ProcessingCancelled(ProcessingError):
    """Raised when the user cancels a running job."""


@dataclass(frozen=True)
class ProcessingResult:
    input_path: Path
    output_path: Path
    duration: float
    engine: str = "ffmpeg"
    warning: str | None = None


ProgressCallback = Callable[[float], None]
MessageCallback = Callable[[str], None]


def media_info(path: Path) -> MediaInfo:
    if not path.is_file():
        raise ProcessingError("The selected file does not exist.")
    try:
        payload = probe_media(path)
    except Exception as exc:
        raise ProcessingError(str(exc)) from exc
    info = MediaInfo.from_probe(path, payload)
    if not info.has_video:
        raise ProcessingError("The selected file does not contain a video stream.")
    if not info.has_audio:
        raise ProcessingError("The selected video does not contain an audio stream.")
    return info


def output_path_for(input_path: Path) -> Path:
    base = input_path.with_name(f"{input_path.stem}_enhanced").with_suffix(".mp4")
    candidate = base
    counter = 2
    while candidate.exists() or candidate == input_path:
        candidate = base.with_name(f"{base.stem}_{counter}{base.suffix}")
        counter += 1
    return candidate


def build_ffmpeg_command(input_path: Path, temporary_output: Path, settings: AudioSettings, ffmpeg_path: Path | None = None) -> list[str]:
    settings.validate()
    if ffmpeg_path is None:
        ffmpeg_path, _ = binaries()
    return [
        str(ffmpeg_path), "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
        "-progress", "pipe:1", "-i", str(input_path), "-map", "0:v:0", "-map", "0:a:0",
        "-map_metadata", "0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-af", build_filter_chain(settings), "-movflags", "+faststart", str(temporary_output),
    ]


def build_audio_extract_command(input_path: Path, output_path: Path, settings: AudioSettings) -> list[str]:
    ffmpeg, _ = binaries()
    command = [
        str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
        "-progress", "pipe:1", "-i", str(input_path), "-map", "0:a:0", "-vn", "-ar", "48000",
    ]
    if settings.channel_mode == "mono":
        command.extend(["-ac", "1"])
    command.extend(["-c:a", "pcm_s16le", "-f", "wav", str(output_path)])
    return command


def build_mux_command(input_path: Path, enhanced_audio: Path, temporary_output: Path, settings: AudioSettings) -> list[str]:
    ffmpeg, _ = binaries()
    return [
        str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
        "-progress", "pipe:1", "-i", str(input_path), "-i", str(enhanced_audio),
        "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "0", "-map_chapters", "0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-af", build_post_filter_chain(settings),
        "-shortest", "-movflags", "+faststart", str(temporary_output),
    ]


def _terminate(process: subprocess.Popen[str]) -> None:
    try:
        process.terminate()
        process.wait(timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        try:
            process.kill()
        except OSError:
            pass


def _run_ffmpeg(command: list[str], duration: float, progress: ProgressCallback | None, message: MessageCallback | None, cancel_event: threading.Event, phase_start: float, phase_end: float) -> None:
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=_creation_flags())
    output_lines: list[str] = []
    try:
        assert process.stdout is not None
        for raw_line in process.stdout:
            if cancel_event.is_set():
                _terminate(process)
                raise ProcessingCancelled("Processing cancelled.")
            line = raw_line.strip()
            if not line:
                continue
            output_lines.append(line)
            if len(output_lines) > 80:
                output_lines.pop(0)
            if line.startswith("out_time_ms=") and progress:
                try:
                    current = int(line.split("=", 1)[1]) / 1_000_000
                    fraction = current / duration if duration else 0.0
                    progress(phase_start + ((phase_end - phase_start) * max(0.0, min(1.0, fraction))))
                except ValueError:
                    pass
            if message and not line.startswith(("out_time_ms=", "progress=", "bitrate=", "speed=")):
                message(line)
        process.stdout.close()
        return_code = process.wait()
    except BrokenPipeError:
        return_code = process.wait()
    if cancel_event.is_set():
        raise ProcessingCancelled("Processing cancelled.")
    if return_code != 0:
        detail = "\n".join(output_lines[-8:])
        raise ProcessingError(detail or f"FFmpeg exited with code {return_code}.")
    if progress:
        progress(phase_end)


class VideoProcessor:
    def process(self, input_path: Path, settings: AudioSettings, progress: ProgressCallback | None = None, message: MessageCallback | None = None, cancel_event: threading.Event | None = None) -> ProcessingResult:
        cancel_event = cancel_event or threading.Event()
        settings.validate()
        info = media_info(input_path)
        output_path = output_path_for(input_path)
        temporary_output = output_path.with_name(f".{output_path.stem}.tmp-{uuid.uuid4().hex}{output_path.suffix}")
        if shutil.disk_usage(output_path.parent).free < 25 * 1024 * 1024:
            raise ProcessingError("There is not enough free disk space to create the output.")
        engine, warning = resolve_engine(settings)
        if warning and message:
            message(warning)
        try:
            if engine.name == "deepfilter":
                try:
                    return self._process_deepfilter(input_path, output_path, temporary_output, info, settings, engine, warning, progress, message, cancel_event)
                except (EngineError, EngineUnavailable) as exc:
                    if cancel_event.is_set():
                        raise ProcessingCancelled("Processing cancelled.") from exc
                    if settings.engine == "deepfilter":
                        raise ProcessingError(str(exc)) from exc
                    warning = f"Professional engine failed; fast FFmpeg fallback used: {exc}"
                    if message:
                        message(warning)
            return self._process_fast(input_path, output_path, temporary_output, info, settings, warning, progress, message, cancel_event)
        except OSError as exc:
            raise ProcessingError(str(exc)) from exc
        finally:
            if temporary_output.exists():
                try:
                    temporary_output.unlink()
                except OSError:
                    pass

    def _process_fast(self, input_path: Path, output_path: Path, temporary_output: Path, info: MediaInfo, settings: AudioSettings, warning: str | None, progress: ProgressCallback | None, message: MessageCallback | None, cancel_event: threading.Event) -> ProcessingResult:
        if message:
            message("Applying fast speech filters...")
        _run_ffmpeg(build_ffmpeg_command(input_path, temporary_output, settings), info.duration, progress, message, cancel_event, 0.0, 1.0)
        if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
            raise ProcessingError("FFmpeg completed without creating an output file.")
        os.replace(temporary_output, output_path)
        if message:
            message("Finished successfully.")
        return ProcessingResult(input_path, output_path, info.duration, "ffmpeg", warning)

    def _process_deepfilter(self, input_path: Path, output_path: Path, temporary_output: Path, info: MediaInfo, settings: AudioSettings, engine: object, warning: str | None, progress: ProgressCallback | None, message: MessageCallback | None, cancel_event: threading.Event) -> ProcessingResult:
        workdir = Path(tempfile.mkdtemp(prefix="fixsound-job-"))
        input_wav = workdir / "input.wav"
        enhanced_dir = workdir / "enhanced"
        try:
            if message:
                message("Extracting audio at 48 kHz...")
            _run_ffmpeg(build_audio_extract_command(input_path, input_wav, settings), info.duration, progress, message, cancel_event, 0.0, 0.2)
            if not input_wav.is_file() or input_wav.stat().st_size == 0:
                raise ProcessingError("Could not extract the source audio.")
            enhanced_audio = engine.process_audio(  # type: ignore[attr-defined]
                input_wav, enhanced_dir, settings,
                progress=lambda value: progress(0.2 + (0.55 * value)) if progress else None,
                message=message, cancel_event=cancel_event,
            )
            if cancel_event.is_set():
                raise ProcessingCancelled("Processing cancelled.")
            if message:
                message("Applying voice filters and rebuilding the video...")
            _run_ffmpeg(build_mux_command(input_path, enhanced_audio, temporary_output, settings), info.duration, progress, message, cancel_event, 0.75, 1.0)
            if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
                raise ProcessingError("The enhanced video was not created.")
            os.replace(temporary_output, output_path)
            if message:
                message("Finished successfully.")
            return ProcessingResult(input_path, output_path, info.duration, "deepfilter", warning)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
