from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class AudioSettings:
    """User-facing settings for human-speech enhancement."""

    # Legacy FFmpeg denoise value is kept for presets and fast mode.
    denoise: float = 0.0
    hum_removal: bool = False
    highpass_hz: int = 0
    lowpass_hz: int = 0
    equalizer_gain_db: float = 0.0
    compressor: bool = False
    loudnorm: bool = True
    deesser: bool = False
    volume: float = 1.0

    # Professional speech-engine controls.
    engine: str = "auto"
    voiceover_profile: str = "natural"
    noise_strength: float = 0.0
    dialogue_enhance: float = 0.0
    mud_cut_db: float = 0.0
    air_gain_db: float = 0.0
    dynamic_eq: bool = False
    declip: bool = True
    speech_normalizer: bool = False
    speech_focus: float = 0.0
    dereverb: bool = False
    deesser_strength: float = 0.5
    compressor_amount: float = 0.55
    limiter: bool = True
    target_lufs: float = -16.0
    true_peak_dbtp: float = -1.5
    loudness_lra: float = 11.0
    two_pass_loudnorm: bool = True
    dry_wet: float = 1.0
    channel_mode: str = "preserve"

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
        if self.engine not in {"auto", "deepfilter", "ffmpeg"}:
            raise ValueError("Engine must be auto, deepfilter, or ffmpeg.")
        if self.voiceover_profile not in {"natural", "broadcast", "interview", "repair", "custom"}:
            raise ValueError("Unknown voiceover profile.")
        if not 0 <= self.noise_strength <= 1:
            raise ValueError("Noise strength must be between 0 and 1.")
        if not 0 <= self.speech_focus <= 1:
            raise ValueError("Speech focus must be between 0 and 1.")
        if not 0 <= self.dialogue_enhance <= 1:
            raise ValueError("Dialogue enhancement must be between 0 and 1.")
        if not 0 <= self.mud_cut_db <= 12:
            raise ValueError("Mud cut must be between 0 and 12 dB.")
        if not -6 <= self.air_gain_db <= 6:
            raise ValueError("Air gain must be between -6 and 6 dB.")
        if not 0 <= self.deesser_strength <= 1:
            raise ValueError("De-esser strength must be between 0 and 1.")
        if not 0 <= self.compressor_amount <= 1:
            raise ValueError("Compressor amount must be between 0 and 1.")
        if not -24 <= self.target_lufs <= -10:
            raise ValueError("Target loudness must be between -24 and -10 LUFS.")
        if not -6 <= self.true_peak_dbtp <= -0.1:
            raise ValueError("True peak must be between -6 and -0.1 dBTP.")
        if not 1 <= self.loudness_lra <= 20:
            raise ValueError("Loudness range must be between 1 and 20 LU.")
        if not 0 <= self.dry_wet <= 1:
            raise ValueError("Dry/wet mix must be between 0 and 1.")
        if self.channel_mode not in {"preserve", "mono"}:
            raise ValueError("Channel mode must be preserve or mono.")

    @property
    def effective_noise_strength(self) -> float:
        """Map the legacy dB control to a useful neural-engine strength."""

        return max(self.noise_strength, min(1.0, self.denoise / 32.0))


@dataclass(frozen=True)
class Preset:
    id: str
    name: str
    description: str
    settings: AudioSettings


@dataclass(frozen=True)
class VoiceoverProfile:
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


@dataclass(frozen=True)
class WaveformData:
    duration: float
    sample_rate: int
    values: tuple[float, ...]


@dataclass(frozen=True)
class AudioAnalysis:
    path: Path
    duration: float
    integrated_lufs: float | None
    true_peak_dbfs: float | None
    noise_floor_dbfs: float | None
    speech_activity: float
    clipping: bool
    hum_frequency: int | None
    silence_ratio: float
    waveform: WaveformData


@dataclass(frozen=True)
class PreviewRequest:
    input_path: Path
    start_seconds: float
    duration_seconds: float
    settings: AudioSettings
    kind: str = "enhanced"

    def validate(self) -> None:
        if self.kind not in {"original", "enhanced"}:
            raise ValueError("Preview kind must be original or enhanced.")
        if self.start_seconds < 0:
            raise ValueError("Preview start cannot be negative.")
        if not 1 <= self.duration_seconds <= 60:
            raise ValueError("Preview duration must be between 1 and 60 seconds.")
        self.settings.validate()


@dataclass(frozen=True)
class EngineStatus:
    name: str
    available: bool
    version: str
    message: str
