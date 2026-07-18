from __future__ import annotations

from .models import AudioSettings


def _number(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _core_filters(settings: AudioSettings, include_denoise: bool) -> list[str]:
    filters: list[str] = []
    if include_denoise and settings.denoise > 0:
        # Adaptive tracking is less brittle than using one fixed noise floor.
        filters.append(f"afftdn=nr={_number(settings.denoise)}:nf=-40:tn=1")
    if settings.hum_removal:
        filters.extend(
            [
                "equalizer=f=50:width_type=h:width=12:g=-18",
                "equalizer=f=100:width_type=h:width=16:g=-14",
                "equalizer=f=150:width_type=h:width=18:g=-10",
            ]
        )
    if settings.highpass_hz:
        filters.append(f"highpass=f={settings.highpass_hz}:p=2")
    if settings.lowpass_hz:
        filters.append(f"lowpass=f={settings.lowpass_hz}:p=2")
    if settings.equalizer_gain_db or settings.speech_focus:
        presence_gain = settings.equalizer_gain_db + (1.5 * settings.speech_focus)
        filters.append(
            "equalizer=f=2800:width_type=o:width=1:"
            f"g={_number(presence_gain)}"
        )
    if settings.deesser:
        intensity = 0.15 + (0.65 * settings.deesser_strength)
        filters.append(f"deesser=i={_number(intensity)}:m=0.5:f=0.5")
    if settings.compressor:
        ratio = 2.0 + (4.0 * settings.compressor_amount)
        threshold = 0.12 - (0.04 * settings.compressor_amount)
        makeup = 1.0 + (2.0 * settings.compressor_amount)
        filters.append(
            "acompressor="
            f"threshold={_number(threshold)}:ratio={_number(ratio)}:"
            f"attack=20:release=250:makeup={_number(makeup)}"
        )
    if settings.volume != 1:
        filters.append(f"volume={_number(settings.volume)}")
    return filters


def build_filter_chain(settings: AudioSettings, include_denoise: bool = True) -> str:
    """Build the safe FFmpeg graph used by fast mode and post-processing."""

    settings.validate()
    core = _core_filters(settings, include_denoise)
    if settings.dry_wet < 0.999 and core:
        dry = 1.0 - settings.dry_wet
        wet = settings.dry_wet
        wet_chain = ",".join(core)
        core = [
            "asplit=2[dry][wet];"
            f"[wet]{wet_chain}[clean];"
            f"[dry][clean]amix=inputs=2:weights={_number(dry)} {_number(wet)}:normalize=0"
        ]
    filters = list(core)
    if settings.loudnorm:
        filters.append(f"loudnorm=I={_number(settings.target_lufs)}:TP=-1.5:LRA=11")
    if settings.limiter and (core or settings.loudnorm):
        filters.append("alimiter=limit=0.95:attack=5:release=50")
    return ",".join(filters) or "anull"


def build_post_filter_chain(settings: AudioSettings) -> str:
    """Build filters that remain after a neural speech engine."""

    return build_filter_chain(settings, include_denoise=False)
