from __future__ import annotations

from .models import AudioSettings


def _number(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def build_filter_chain(settings: AudioSettings) -> str:
    """Convert safe UI settings into an FFmpeg audio filter graph."""

    settings.validate()
    filters: list[str] = []
    if settings.denoise > 0:
        filters.append(f"afftdn=nr={_number(settings.denoise)}:nf=-40")
    if settings.hum_removal:
        filters.extend(
            [
                "equalizer=f=50:width_type=h:width=12:g=-18",
                "equalizer=f=100:width_type=h:width=16:g=-14",
            ]
        )
    if settings.highpass_hz:
        filters.append(f"highpass=f={settings.highpass_hz}")
    if settings.lowpass_hz:
        filters.append(f"lowpass=f={settings.lowpass_hz}")
    if settings.equalizer_gain_db:
        filters.append(
            "equalizer=f=2500:width_type=o:width=1:"
            f"g={_number(settings.equalizer_gain_db)}"
        )
    if settings.deesser:
        filters.append("deesser=i=0.2:m=0.5:f=0.5")
    if settings.compressor:
        filters.append("acompressor=threshold=0.1:ratio=3:attack=20:release=250:makeup=2")
    if settings.volume != 1:
        filters.append(f"volume={_number(settings.volume)}")
    if settings.loudnorm:
        filters.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    return ",".join(filters) or "anull"

