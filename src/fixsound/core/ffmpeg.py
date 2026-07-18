from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


class DependencyError(RuntimeError):
    """Raised when the media engine is not available."""


def _candidate_directories() -> list[Path]:
    candidates: list[Path] = []
    configured = os.environ.get("FIXSOUND_FFMPEG_DIR")
    if configured:
        candidates.append(Path(configured))
    if hasattr(sys, "_MEIPASS"):
        candidates.append(Path(sys._MEIPASS) / "vendor" / "ffmpeg")
    candidates.append(Path(sys.executable).resolve().parent / "vendor" / "ffmpeg")
    project_root = Path(__file__).resolve().parents[3]
    candidates.append(project_root / "vendor" / "ffmpeg")
    return candidates


def locate_binary(name: str) -> Path:
    """Find a bundled binary first, then permit a development PATH fallback."""

    for directory in _candidate_directories():
        path = directory / name
        if path.is_file():
            return path
    on_path = shutil.which(Path(name).stem)
    if on_path:
        return Path(on_path)
    raise DependencyError(
        f"{name} was not found. The installed FixSound package should include it; "
        "for development install FFmpeg or set FIXSOUND_FFMPEG_DIR."
    )


def binaries() -> tuple[Path, Path]:
    return locate_binary("ffmpeg.exe"), locate_binary("ffprobe.exe")


def _creation_flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def probe_media(path: Path) -> dict[str, Any]:
    _, ffprobe = binaries()
    command = [
        str(ffprobe),
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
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
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise RuntimeError(detail or "FFprobe could not read this file.")
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("FFprobe returned invalid media information.") from exc

