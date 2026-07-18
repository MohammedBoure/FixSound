from __future__ import annotations

from dataclasses import replace

from .models import AudioSettings, Preset, VoiceoverProfile


PRESETS: tuple[Preset, ...] = (
    Preset("light", "Light cleanup", "Gentle noise reduction while preserving the natural sound.",
           AudioSettings(denoise=10, highpass_hz=70, lowpass_hz=16000, loudnorm=True, target_lufs=-16)),
    Preset("speech", "Speech clarity", "A balanced profile for dialogue, interviews, and voice recordings.",
           AudioSettings(denoise=20, noise_strength=0.5, highpass_hz=80, lowpass_hz=16000,
                         equalizer_gain_db=1.5, speech_focus=0.55, dialogue_enhance=0.35,
                         mud_cut_db=2.0, compressor=True, compressor_amount=0.45,
                         loudnorm=True, deesser=True, deesser_strength=0.4)),
    Preset("strong", "Strong denoise", "More aggressive cleanup for constant background noise.",
           AudioSettings(denoise=32, noise_strength=0.9, highpass_hz=100, lowpass_hz=14000,
                         equalizer_gain_db=1.5, speech_focus=0.65, dialogue_enhance=0.45,
                         mud_cut_db=3.0, compressor=True, compressor_amount=0.65,
                         loudnorm=True, deesser=True, deesser_strength=0.5)),
    Preset("hum", "Electrical hum", "Reduces common 50/60 Hz electrical hum and normalizes loudness.",
           AudioSettings(denoise=12, noise_strength=0.35, hum_removal=True, highpass_hz=80,
                         lowpass_hz=16000, loudnorm=True)),
    Preset("loudness", "Loudness balance", "Raises quiet audio and makes volume more consistent.",
           AudioSettings(compressor=True, compressor_amount=0.5, loudnorm=True, volume=1.15)),
    Preset("low-volume", "Quiet recording", "For recordings where speech is present but too quiet.",
           AudioSettings(denoise=12, noise_strength=0.35, highpass_hz=80, lowpass_hz=15000,
                         speech_focus=0.45, compressor=True, compressor_amount=0.7,
                         loudnorm=True, volume=1.35)),
)


VOICEOVER_PROFILES: tuple[VoiceoverProfile, ...] = (
    VoiceoverProfile("natural", "Voiceover Natural", "Clean, clear and comfortable for long-form narration.",
                     AudioSettings(voiceover_profile="natural", engine="auto", noise_strength=0.48,
                                   highpass_hz=75, lowpass_hz=17000, speech_focus=0.5,
                                   dialogue_enhance=0.25, mud_cut_db=1.5, air_gain_db=0.5,
                                   dynamic_eq=True, speech_normalizer=True, compressor=True, compressor_amount=0.42,
                                   loudnorm=True, target_lufs=-16, true_peak_dbtp=-1.5,
                                   loudness_lra=8, deesser=True, deesser_strength=0.35)),
    VoiceoverProfile("broadcast", "Voiceover Broadcast", "Fuller, more present and controlled for commercial narration.",
                     AudioSettings(voiceover_profile="broadcast", engine="auto", noise_strength=0.68,
                                   highpass_hz=80, lowpass_hz=18000, speech_focus=0.75,
                                   dialogue_enhance=0.6, mud_cut_db=2.5, air_gain_db=1.0,
                                   dynamic_eq=True, speech_normalizer=True, compressor=True, compressor_amount=0.72,
                                   loudnorm=True, target_lufs=-14, true_peak_dbtp=-1.0,
                                   loudness_lra=6, deesser=True, deesser_strength=0.55)),
    VoiceoverProfile("interview", "Clean Interview", "Natural dialogue treatment for interviews and conversations.",
                     AudioSettings(voiceover_profile="interview", engine="auto", noise_strength=0.55,
                                   highpass_hz=70, lowpass_hz=16000, speech_focus=0.42,
                                   dialogue_enhance=0.3, mud_cut_db=1.5, compressor=True,
                                   compressor_amount=0.38, loudnorm=True, target_lufs=-16,
                                   true_peak_dbtp=-1.5, deesser=True, deesser_strength=0.3)),
    VoiceoverProfile("repair", "Strong Noise Repair", "A stronger restoration profile for difficult constant noise.",
                     AudioSettings(voiceover_profile="repair", engine="auto", noise_strength=0.95,
                                   denoise=34, highpass_hz=105, lowpass_hz=14500, speech_focus=0.7,
                                   dialogue_enhance=0.5, mud_cut_db=3.0, dynamic_eq=True,
                                   compressor=True, compressor_amount=0.78, loudnorm=True,
                                   target_lufs=-16, true_peak_dbtp=-1.5, deesser=True,
                                   deesser_strength=0.6)),
)


def get_preset(preset_id: str) -> Preset:
    for preset in PRESETS:
        if preset.id == preset_id:
            return replace(preset, settings=replace(preset.settings))
    raise KeyError(f"Unknown preset: {preset_id}")


def get_voiceover_profile(profile_id: str) -> VoiceoverProfile:
    for profile in VOICEOVER_PROFILES:
        if profile.id == profile_id:
            return replace(profile, settings=replace(profile.settings))
    raise KeyError(f"Unknown voiceover profile: {profile_id}")
