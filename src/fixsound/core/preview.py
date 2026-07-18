from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from threading import Event
from typing import Callable

from .engines import EngineError, FfmpegSpeechEngine, resolve_engine
from .ffmpeg import _creation_flags, binaries
from .filters import build_post_filter_chain
from .models import AudioSettings, PreviewRequest
from .media import inspect_media


class PreviewError(RuntimeError):
    """Raised when a short audio preview cannot be rendered."""


MessageCallback = Callable[[str], None]


def _extract_command(request: PreviewRequest, output: Path) -> list[str]:
    ffmpeg, _ = binaries()
    command = [
        str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
        "-ss", f"{request.start_seconds:.3f}", "-i", str(request.input_path),
        "-t", f"{request.duration_seconds:.3f}", "-map", "0:a:0", "-vn", "-ar", "48000",
    ]
    if request.settings.channel_mode == "mono":
        command.extend(["-ac", "1"])
    command.extend(["-c:a", "pcm_s16le", "-f", "wav", str(output)])
    return command


def _post_command(input_wav: Path, output_wav: Path, settings: AudioSettings) -> list[str]:
    ffmpeg, _ = binaries()
    return [
        str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
        "-i", str(input_wav), "-af", build_post_filter_chain(settings),
        "-ar", "48000", "-c:a", "pcm_s16le", "-f", "wav", str(output_wav),
    ]


def _run(command: list[str], cancel_event: Event | None = None) -> str:
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", creationflags=_creation_flags())
    while process.poll() is None:
        if cancel_event and cancel_event.is_set():
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
            raise PreviewError("Preview rendering was cancelled.")
        time.sleep(0.1)
    stdout, stderr = process.communicate()
    if process.returncode != 0:
        raise PreviewError((stderr or stdout).strip() or "FFmpeg could not render the audio preview.")
    return stdout or ""


def render_preview(request: PreviewRequest, cancel_event: Event | None = None, message: MessageCallback | None = None) -> Path:
    request.validate()
    info = inspect_media(request.input_path).info
    if request.start_seconds >= info.duration:
        raise PreviewError("Preview start is beyond the end of the video.")
    actual_duration = min(request.duration_seconds, info.duration - request.start_seconds)
    if actual_duration < 0.25:
        raise PreviewError("The selected preview section is too short.")
    request = PreviewRequest(request.input_path, request.start_seconds, actual_duration, request.settings, request.kind)
    preview_dir = Path(tempfile.gettempdir()) / "FixSound" / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    output = preview_dir / f"preview-{request.kind}-{uuid.uuid4().hex}.wav"
    workdir = Path(tempfile.mkdtemp(prefix="fixsound-preview-"))
    extracted = workdir / "input.wav"
    enhanced_dir = workdir / "enhanced"
    postprocessed = workdir / "postprocessed.wav"
    try:
        if message:
            message("Extracting the selected audio section...")
        _run(_extract_command(request, extracted), cancel_event)
        if request.kind == "original":
            shutil.copyfile(extracted, output)
        else:
            engine, warning = resolve_engine(request.settings)
            if message and warning:
                message(warning)
            try:
                enhanced = engine.process_audio(extracted, enhanced_dir, request.settings, message=message, cancel_event=cancel_event)
            except EngineError as exc:
                if request.settings.engine == "deepfilter":
                    raise PreviewError(str(exc)) from exc
                fallback_engine = FfmpegSpeechEngine()
                if not fallback_engine.is_available():
                    raise PreviewError(str(exc)) from exc
                enhanced = fallback_engine.process_audio(extracted, enhanced_dir, request.settings, message=message, cancel_event=cancel_event)
            if engine.name == "deepfilter":
                _run(_post_command(enhanced, postprocessed, request.settings), cancel_event)
                shutil.copyfile(postprocessed, output)
            else:
                shutil.copyfile(enhanced, output)
        if not output.is_file() or output.stat().st_size == 0:
            raise PreviewError("Preview processing completed without creating audio.")
        return output
    except (OSError, EngineError) as exc:
        output.unlink(missing_ok=True)
        raise PreviewError(str(exc)) from exc
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def render_audio_preview(input_path: Path, settings: AudioSettings, start_seconds: float, duration_seconds: float) -> Path:
    return render_preview(PreviewRequest(input_path, start_seconds, duration_seconds, settings, "enhanced"))


def render_original_audio_preview(input_path: Path, settings: AudioSettings, start_seconds: float, duration_seconds: float) -> Path:
    return render_preview(PreviewRequest(input_path, start_seconds, duration_seconds, settings, "original"))


def remove_preview(path: Path | None) -> None:
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass
