from __future__ import annotations

from .loudness import LoudnessStats, build_loudnorm_filter
from .models import AudioSettings


def _number(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _core_filters(settings: AudioSettings, include_denoise: bool, clipping: bool = False, hum_frequency: int | None = None) -> list[str]:
    filters: list[str] = []
    if clipping and settings.declip:
        filters.append("adeclip=w=55:o=75:a=8")
    if include_denoise and (settings.denoise > 0 or settings.effective_noise_strength > 0):
        reduction = max(6.0, settings.denoise, settings.effective_noise_strength * 32.0)
        filters.append(f"afftdn=nr={_number(reduction)}:nf=-40:tn=1")
    if settings.hum_removal or hum_frequency:
        base = hum_frequency or 50
        filters.extend([f"equalizer=f={base}:width_type=h:width=12:g=-18",
                        f"equalizer=f={base * 2}:width_type=h:width=16:g=-14",
                        f"equalizer=f={base * 3}:width_type=h:width=18:g=-10"])
    if settings.highpass_hz:
        filters.append(f"highpass=f={settings.highpass_hz}:p=2")
    if settings.lowpass_hz:
        filters.append(f"lowpass=f={settings.lowpass_hz}:p=2")
    if settings.mud_cut_db:
        filters.append(f"equalizer=f=280:width_type=o:width=1.1:g=-{_number(settings.mud_cut_db)}")
    presence_gain = settings.equalizer_gain_db + (1.5 * settings.speech_focus) + (1.5 * settings.dialogue_enhance)
    if presence_gain:
        filters.append(f"equalizer=f=3200:width_type=o:width=1:g={_number(presence_gain)}")
    if settings.air_gain_db:
        filters.append(f"equalizer=f=10000:width_type=o:width=0.8:g={_number(settings.air_gain_db)}")
    if settings.dynamic_eq:
        filters.append("adynamicequalizer=threshold=0.35:dfrequency=2500:dqfactor=1.2:tfrequency=3200:tqfactor=0.9:attack=20:release=180:ratio=1.6:range=4:auto=adaptive")
    if settings.dialogue_enhance:
        enhance = 0.8 + (1.2 * settings.dialogue_enhance)
        voice = 2.0 + (4.0 * settings.dialogue_enhance)
        filters.append(f"dialoguenhance=original=0.2:enhance={_number(enhance)}:voice={_number(voice)}")
    if settings.deesser:
        intensity = 0.15 + (0.65 * settings.deesser_strength)
        filters.append(f"deesser=i={_number(intensity)}:m=0.5:f=0.5")
    if settings.compressor:
        ratio = 2.0 + (4.0 * settings.compressor_amount)
        threshold = 0.12 - (0.04 * settings.compressor_amount)
        makeup = 1.0 + (2.0 * settings.compressor_amount)
        filters.append(f"acompressor=threshold={_number(threshold)}:ratio={_number(ratio)}:attack=20:release=250:makeup={_number(makeup)}")
    if settings.speech_normalizer:
        compression = 1.1 + (0.8 * settings.compressor_amount)
        filters.append(f"speechnorm=peak=0.92:expansion=1.15:compression={_number(compression)}:threshold=0.02:raise=0.001:fall=0.001")
    if settings.volume != 1:
        filters.append(f"volume={_number(settings.volume)}")
    return filters


def _with_dry_wet(core: list[str], dry_wet: float) -> list[str]:
    if dry_wet >= 0.999 or not core:
        return core
    dry = 1.0 - dry_wet
    wet = dry_wet
    return ["asplit=2[dry][wet];" + f"[wet]{','.join(core)}[clean];" + f"[dry][clean]amix=inputs=2:weights={_number(dry)} {_number(wet)}:normalize=0"]


def build_filter_chain(settings: AudioSettings, include_denoise: bool = True, clipping: bool = False, hum_frequency: int | None = None, loudness_stats: LoudnessStats | None = None) -> str:
    settings.validate()
    core = _with_dry_wet(_core_filters(settings, include_denoise, clipping, hum_frequency), settings.dry_wet)
    filters = list(core)
    if settings.loudnorm:
        filters.append(build_loudnorm_filter(settings.target_lufs, settings.true_peak_dbtp, settings.loudness_lra, loudness_stats))
    if settings.limiter and (core or settings.loudnorm):
        filters.append("alimiter=limit=0.95:attack=5:release=50")
    return ",".join(filters) or "anull"


def build_post_filter_chain(settings: AudioSettings, clipping: bool = False, hum_frequency: int | None = None, loudness_stats: LoudnessStats | None = None) -> str:
    return build_filter_chain(settings, include_denoise=False, clipping=clipping, hum_frequency=hum_frequency, loudness_stats=loudness_stats)


def build_loudness_chain(settings: AudioSettings, loudness_stats: LoudnessStats | None = None) -> str:
    filters: list[str] = []
    if settings.loudnorm:
        filters.append(build_loudnorm_filter(settings.target_lufs, settings.true_peak_dbtp, settings.loudness_lra, loudness_stats))
    if settings.limiter and filters:
        filters.append("alimiter=limit=0.95:attack=5:release=50")
    return ",".join(filters) or "anull"


def build_pre_loudness_chain(settings: AudioSettings, include_denoise: bool = False, clipping: bool = False, hum_frequency: int | None = None) -> str:
    settings.validate()
    core = _with_dry_wet(_core_filters(settings, include_denoise, clipping, hum_frequency), settings.dry_wet)
    return ",".join(core) or "anull"
