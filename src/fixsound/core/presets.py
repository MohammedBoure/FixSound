from __future__ import annotations

from dataclasses import replace

from .models import AudioSettings, Preset


PRESETS: tuple[Preset, ...] = (
    Preset(
        "light",
        "Light cleanup",
        "Gentle noise reduction while preserving the natural sound.",
        AudioSettings(denoise=10, highpass_hz=70, lowpass_hz=16000, loudnorm=True),
    ),
    Preset(
        "speech",
        "Speech clarity",
        "A balanced profile for dialogue, interviews, and voice recordings.",
        AudioSettings(
            denoise=20,
            highpass_hz=90,
            lowpass_hz=14000,
            equalizer_gain_db=2.5,
            compressor=True,
            loudnorm=True,
        ),
    ),
    Preset(
        "strong",
        "Strong denoise",
        "More aggressive cleanup for constant background noise.",
        AudioSettings(
            denoise=32,
            highpass_hz=110,
            lowpass_hz=11000,
            equalizer_gain_db=2,
            compressor=True,
            loudnorm=True,
        ),
    ),
    Preset(
        "hum",
        "Electrical hum",
        "Reduces common 50/100 Hz electrical hum and normalizes loudness.",
        AudioSettings(
            denoise=12,
            hum_removal=True,
            highpass_hz=80,
            lowpass_hz=15000,
            loudnorm=True,
        ),
    ),
    Preset(
        "loudness",
        "Loudness balance",
        "Raises quiet audio and makes volume more consistent.",
        AudioSettings(compressor=True, loudnorm=True, volume=1.35),
    ),
    Preset(
        "low-volume",
        "Quiet recording",
        "For recordings where speech is present but too quiet.",
        AudioSettings(
            denoise=12,
            highpass_hz=80,
            lowpass_hz=14000,
            compressor=True,
            loudnorm=True,
            volume=1.8,
        ),
    ),
)


def get_preset(preset_id: str) -> Preset:
    for preset in PRESETS:
        if preset.id == preset_id:
            return replace(preset, settings=replace(preset.settings))
    raise KeyError(f"Unknown preset: {preset_id}")

