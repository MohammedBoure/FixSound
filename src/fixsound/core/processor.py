from __future__ import annotations

import os
import shutil
import subprocess
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .ffmpeg import _creation_flags, binaries, probe_media
from .filters import build_filter_chain
from .models import AudioSettings, MediaInfo


class ProcessingError(RuntimeError):
    """Raised when FFmpeg cannot create a valid output."""


class ProcessingCancelled(ProcessingError):
    """Raised when the user cancels a running job."""


@dataclass(frozen=True)
class ProcessingResult:
    input_path: Path
    output_path: Path
    duration: float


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
    """Return a non-destructive MP4 output path beside the source."""

    base = input_path.with_name(f"{input_path.stem}_enhanced").with_suffix(".mp4")
    candidate = base
    counter = 2
    while candidate.exists() or candidate == input_path:
        candidate = base.with_name(f"{base.stem}_{counter}{base.suffix}")
        counter += 1
    return candidate


def build_ffmpeg_command(
    input_path: Path,
    temporary_output: Path,
    settings: AudioSettings,
    ffmpeg_path: Path | None = None,
) -> list[str]:
    settings.validate()
    if ffmpeg_path is None:
        ffmpeg_path, _ = binaries()
    return [
        str(ffmpeg_path),
        "-hide_banner",
        "-nostdin",
        "-y",
        "-loglevel",
        "error",
        "-progress",
        "pipe:1",
        "-i",
        str(input_path),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-map_metadata",
        "0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-af",
        build_filter_chain(settings),
        "-movflags",
        "+faststart",
        str(temporary_output),
    ]


class VideoProcessor:
    def process(
        self,
        input_path: Path,
        settings: AudioSettings,
        progress: ProgressCallback | None = None,
        message: MessageCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ProcessingResult:
        cancel_event = cancel_event or threading.Event()
        info = media_info(input_path)
        output_path = output_path_for(input_path)
        temporary_output = output_path.with_name(
            f".{output_path.stem}.tmp-{uuid.uuid4().hex}{output_path.suffix}"
        )
        if shutil.disk_usage(output_path.parent).free < 25 * 1024 * 1024:
            raise ProcessingError("There is not enough free disk space to create the output.")

        command = build_ffmpeg_command(input_path, temporary_output, settings)
        if message:
            message("Starting FFmpeg…")
        process: subprocess.Popen[str] | None = None
        output_lines: list[str] = []
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=_creation_flags(),
            )
            assert process.stdout is not None
            for raw_line in process.stdout:
                line = raw_line.strip()
                if not line:
                    continue
                output_lines.append(line)
                if len(output_lines) > 80:
                    output_lines.pop(0)
                if line.startswith("out_time_ms="):
                    try:
                        current = int(line.split("=", 1)[1]) / 1_000_000
                        fraction = current / info.duration if info.duration else 0
                        if progress:
                            progress(max(0.0, min(0.99, fraction)))
                    except ValueError:
                        pass
                elif line.startswith("progress=") and line.endswith("end") and progress:
                    progress(1.0)
                if cancel_event.is_set():
                    process.terminate()
                    process.wait(timeout=3)
                    raise ProcessingCancelled("Processing cancelled.")
            process.stdout.close()
            return_code = process.wait()
            if cancel_event.is_set():
                raise ProcessingCancelled("Processing cancelled.")
            if return_code != 0:
                detail = "\n".join(output_lines[-8:])
                raise ProcessingError(detail or f"FFmpeg exited with code {return_code}.")
            if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
                raise ProcessingError("FFmpeg completed without creating an output file.")
            os.replace(temporary_output, output_path)
            if progress:
                progress(1.0)
            if message:
                message("Finished successfully.")
            return ProcessingResult(input_path, output_path, info.duration)
        except subprocess.TimeoutExpired:
            if process is not None:
                process.kill()
            raise ProcessingCancelled("Processing cancelled.")
        except OSError as exc:
            raise ProcessingError(str(exc)) from exc
        finally:
            if temporary_output.exists():
                try:
                    temporary_output.unlink()
                except OSError:
                    pass

