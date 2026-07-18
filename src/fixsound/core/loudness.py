from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from .ffmpeg import _creation_flags, binaries


class LoudnessError(RuntimeError):
    """Raised when FFmpeg cannot measure or normalize loudness."""


@dataclass(frozen=True)
class LoudnessStats:
    input_i: float
    input_tp: float
    input_lra: float
    input_thresh: float
    target_offset: float


def _number(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".")


def build_loudnorm_filter(target_lufs: float, true_peak_dbtp: float, lra: float, stats: LoudnessStats | None = None) -> str:
    values = [
        f"I={_number(target_lufs)}",
        f"TP={_number(true_peak_dbtp)}",
        f"LRA={_number(lra)}",
    ]
    if stats is not None:
        values.extend(
            [
                "measured_I=" + _number(stats.input_i),
                "measured_TP=" + _number(stats.input_tp),
                "measured_LRA=" + _number(stats.input_lra),
                "measured_thresh=" + _number(stats.input_thresh),
                "offset=" + _number(stats.target_offset),
                "linear=true",
                "print_format=summary",
            ]
        )
    return "loudnorm=" + ":".join(values)


def measure_loudness(path: Path, target_lufs: float = -16.0, true_peak_dbtp: float = -1.5, lra: float = 11.0, cancel_event: Event | None = None) -> LoudnessStats:
    if cancel_event and cancel_event.is_set():
        raise LoudnessError("Loudness measurement was cancelled.")
    ffmpeg, _ = binaries()
    command = [
        str(ffmpeg), "-hide_banner", "-nostdin", "-i", str(path), "-vn", "-af",
        f"loudnorm=I={target_lufs}:TP={true_peak_dbtp}:LRA={lra}:print_format=json",
        "-f", "null", "-",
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
    if cancel_event and cancel_event.is_set():
        raise LoudnessError("Loudness measurement was cancelled.")
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise LoudnessError(detail or "FFmpeg could not measure loudness.")
    payloads = re.findall(r"\{\s*\"input_i\".*?\}", completed.stderr or "", flags=re.DOTALL)
    if not payloads:
        raise LoudnessError("FFmpeg did not return loudness measurements.")
    try:
        payload = json.loads(payloads[-1])
        return LoudnessStats(
            float(payload["input_i"]),
            float(payload["input_tp"]),
            float(payload["input_lra"]),
            float(payload["input_thresh"]),
            float(payload["target_offset"]),
        )
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise LoudnessError("FFmpeg returned an invalid loudness report.") from exc
