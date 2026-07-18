from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from .ffmpeg import probe_media
from .models import AudioSettings, MediaInfo


MediaKind = Literal["audio", "video"]
OutputKind = Literal["audio", "video"]
AudioFormat = Literal["wav", "mp3"]


class MediaError(RuntimeError):
    """Raised when a media asset cannot be inspected or exported safely."""


@dataclass(frozen=True)
class MediaAsset:
    path: Path
    info: MediaInfo

    @property
    def kind(self) -> MediaKind:
        return "video" if self.info.has_video else "audio"

    @property
    def display_name(self) -> str:
        return self.path.name


@dataclass
class AudioProject:
    """One-track, non-destructive editing state prepared for future tracks."""

    asset: MediaAsset
    settings: AudioSettings = field(default_factory=AudioSettings)
    selection_start: float = 0.0
    selection_duration: float | None = None

    @property
    def selection_end(self) -> float | None:
        if self.selection_duration is None:
            return None
        return self.selection_start + self.selection_duration


@dataclass(frozen=True)
class AudioExportRequest:
    source_path: Path
    output_kind: OutputKind = "audio"
    audio_format: AudioFormat = "wav"
    output_path: Path | None = None
    settings: AudioSettings = field(default_factory=AudioSettings)
    start_seconds: float | None = None
    duration_seconds: float | None = None
    enhance: bool = True

    def validate(self) -> None:
        if not self.source_path.is_file():
            raise MediaError("The selected media file does not exist.")
        if self.output_kind not in {"audio", "video"}:
            raise MediaError("Output kind must be audio or video.")
        if self.output_kind == "audio" and self.audio_format not in {"wav", "mp3"}:
            raise MediaError("Audio format must be WAV or MP3.")
        if self.output_kind == "video" and self.audio_format != "wav":
            raise MediaError("Video output uses MP4 with AAC audio.")
        if self.start_seconds is not None and self.start_seconds < 0:
            raise MediaError("Selection start cannot be negative.")
        if self.duration_seconds is not None and self.duration_seconds <= 0:
            raise MediaError("Selection duration must be positive.")
        if self.output_path is not None and self.output_path.resolve() == self.source_path.resolve():
            raise MediaError("The original file cannot be overwritten.")
        self.settings.validate()


@dataclass(frozen=True)
class AudioProcessingResult:
    input_path: Path
    output_path: Path
    duration: float
    engine: str
    output_kind: OutputKind
    format: str
    warning: str | None = None


def inspect_media(path: Path) -> MediaAsset:
    if not path.is_file():
        raise MediaError("The selected media file does not exist.")
    try:
        info = MediaInfo.from_probe(path, probe_media(path))
    except Exception as exc:
        raise MediaError(str(exc)) from exc
    if not info.has_audio:
        raise MediaError("The selected file does not contain an audio stream.")
    return MediaAsset(path, info)


def _unique_path(base: Path) -> Path:
    candidate = base
    counter = 2
    while candidate.exists():
        candidate = base.with_name(f"{base.stem}_{counter}{base.suffix}")
        counter += 1
    return candidate


def default_audio_output_path(input_path: Path, audio_format: AudioFormat = "wav", output_dir: Path | None = None) -> Path:
    if audio_format not in {"wav", "mp3"}:
        raise MediaError("Audio output must be WAV or MP3.")
    folder = output_dir or input_path.parent
    return _unique_path(folder / f"{input_path.stem}_enhanced.{audio_format}")
