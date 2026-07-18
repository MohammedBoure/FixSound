from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class AudioSettings:
    """User-facing audio filter settings."""

    denoise: float = 0.0
    hum_removal: bool = False
    highpass_hz: int = 0
    lowpass_hz: int = 0
    equalizer_gain_db: float = 0.0
    compressor: bool = False
    loudnorm: bool = True
    deesser: bool = False
    volume: float = 1.0

    def validate(self) -> None:
        if not 0 <= self.denoise <= 40:
            raise ValueError("Denoise must be between 0 and 40 dB.")
        if not 0 <= self.highpass_hz <= 1000:
            raise ValueError("High-pass must be between 0 and 1000 Hz.")
        if not 0 <= self.lowpass_hz <= 20000:
            raise ValueError("Low-pass must be between 0 and 20000 Hz.")
        if self.highpass_hz and self.lowpass_hz and self.highpass_hz >= self.lowpass_hz:
            raise ValueError("High-pass must be lower than low-pass.")
        if not -12 <= self.equalizer_gain_db <= 12:
            raise ValueError("Equalizer gain must be between -12 and 12 dB.")
        if not 0.25 <= self.volume <= 4:
            raise ValueError("Volume must be between 0.25x and 4x.")


@dataclass(frozen=True)
class Preset:
    id: str
    name: str
    description: str
    settings: AudioSettings


@dataclass(frozen=True)
class MediaInfo:
    path: Path
    duration: float
    has_video: bool
    has_audio: bool
    width: int = 0
    height: int = 0
    video_codec: str = ""
    audio_codec: str = ""
    sample_rate: int = 0
    channels: int = 0

    @property
    def duration_text(self) -> str:
        total = max(0, int(self.duration + 0.5))
        hours, remainder = divmod(total, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"

    @classmethod
    def from_probe(cls, path: Path, payload: dict[str, Any]) -> "MediaInfo":
        streams = payload.get("streams") or []
        video = next((item for item in streams if item.get("codec_type") == "video"), {})
        audio = next((item for item in streams if item.get("codec_type") == "audio"), {})
        format_info = payload.get("format") or {}
        duration_value = audio.get("duration") or video.get("duration") or format_info.get("duration") or 0
        try:
            duration = float(duration_value)
        except (TypeError, ValueError):
            duration = 0.0
        try:
            sample_rate = int(audio.get("sample_rate") or 0)
        except (TypeError, ValueError):
            sample_rate = 0
        return cls(
            path=path,
            duration=duration,
            has_video=bool(video),
            has_audio=bool(audio),
            width=int(video.get("width") or 0),
            height=int(video.get("height") or 0),
            video_codec=str(video.get("codec_name") or ""),
            audio_codec=str(audio.get("codec_name") or ""),
            sample_rate=sample_rate,
            channels=int(audio.get("channels") or 0),
        )

