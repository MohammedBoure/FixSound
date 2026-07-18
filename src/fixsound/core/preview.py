from __future__ import annotations

import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

from .ffmpeg import _creation_flags, binaries
from .filters import build_filter_chain
from .models import AudioSettings
from .processor import media_info


class PreviewError(RuntimeError):
    """Raised when a short audio preview cannot be rendered."""


def render_audio_preview(
    input_path: Path,
    settings: AudioSettings,
    start_seconds: float,
    duration_seconds: float,
) -> Path:
    """Render only a short filtered WAV so the user can hear it before export."""

    if start_seconds < 0:
        raise PreviewError("Preview start cannot be negative.")
    if not 1 <= duration_seconds <= 60:
        raise PreviewError("Preview duration must be between 1 and 60 seconds.")
    info = media_info(input_path)
    if start_seconds >= info.duration:
        raise PreviewError("Preview start is beyond the end of the video.")
    duration_seconds = min(duration_seconds, info.duration - start_seconds)
    if duration_seconds < 0.25:
        raise PreviewError("The selected preview section is too short.")

    ffmpeg, _ = binaries()
    preview_dir = Path(tempfile.gettempdir()) / "FixSound" / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    output = preview_dir / f"preview-{uuid.uuid4().hex}.wav"
    command = [
        str(ffmpeg),
        "-hide_banner",
        "-nostdin",
        "-y",
        "-loglevel",
        "error",
        "-ss",
        f"{start_seconds:.3f}",
        "-i",
        str(input_path),
        "-t",
        f"{duration_seconds:.3f}",
        "-map",
        "0:a:0",
        "-vn",
        "-af",
        build_filter_chain(settings),
        "-ar",
        "48000",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        "-f",
        "wav",
        str(output),
    ]
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_creation_flags(),
        check=False,
    )
    if completed.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
        detail = (completed.stderr or completed.stdout).strip()
        output.unlink(missing_ok=True)
        raise PreviewError(detail or "FFmpeg could not render the audio preview.")
    return output


def remove_preview(path: Path | None) -> None:
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass

