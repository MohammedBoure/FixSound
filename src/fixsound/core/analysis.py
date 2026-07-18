from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
import tempfile
from array import array
from pathlib import Path
from threading import Event

from .ffmpeg import _creation_flags, binaries, probe_media
from .models import AudioAnalysis, WaveformData


SAMPLE_RATE = 48_000
METRIC_FRAME_SAMPLES = SAMPLE_RATE // 50  # 20 ms
HUM_ANALYSIS_SAMPLES = SAMPLE_RATE * 2


class AnalysisError(RuntimeError):
    """Raised when audio analysis cannot be completed."""


def _duration_from_probe(path: Path) -> float:
    payload = probe_media(path)
    streams = payload.get("streams") or []
    audio = next((item for item in streams if item.get("codec_type") == "audio"), {})
    video = next((item for item in streams if item.get("codec_type") == "video"), {})
    format_info = payload.get("format") or {}
    value = audio.get("duration") or video.get("duration") or format_info.get("duration") or 0
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return 0.0


def _pcm_command(path: Path, start_seconds: float, duration_seconds: float | None) -> list[str]:
    ffmpeg, _ = binaries()
    command = [
        str(ffmpeg),
        "-hide_banner",
        "-nostdin",
        "-loglevel",
        "error",
        "-ss",
        f"{max(0.0, start_seconds):.3f}",
        "-i",
        str(path),
    ]
    if duration_seconds is not None:
        command.extend(["-t", f"{max(0.0, duration_seconds):.3f}"])
    command.extend(["-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "pipe:1"])
    return command


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int((len(ordered) - 1) * fraction)))
    return ordered[index]


def _dbfs(value: float) -> float:
    return 20.0 * math.log10(max(value, 1e-9))


def _goertzel_power(samples: list[float], frequency: float) -> float:
    if not samples:
        return 0.0
    k = int(0.5 + len(samples) * frequency / SAMPLE_RATE)
    omega = 2.0 * math.pi * k / len(samples)
    coefficient = 2.0 * math.cos(omega)
    previous = 0.0
    previous2 = 0.0
    for value in samples:
        current = value + coefficient * previous - previous2
        previous2, previous = previous, current
    return max(0.0, previous2 * previous2 + previous * previous - coefficient * previous * previous2)


def _detect_hum(samples: list[float]) -> int | None:
    if len(samples) < SAMPLE_RATE // 2:
        return None
    mean = sum(samples) / len(samples)
    centered = [sample - mean for sample in samples]
    total = sum(value * value for value in centered) or 1.0
    scores = {frequency: _goertzel_power(centered, frequency) / total for frequency in (50, 60)}
    frequency, score = max(scores.items(), key=lambda item: item[1])
    return frequency if score >= 0.012 else None


def _stream_pcm(
    path: Path,
    duration: float,
    start_seconds: float = 0.0,
    duration_seconds: float | None = None,
    points: int = 1200,
    cancel_event: Event | None = None,
) -> tuple[WaveformData, list[float], list[float], list[float], bool, list[float]]:
    wave_samples = max(1, int(max(duration_seconds or duration, 0.1) * SAMPLE_RATE / max(points, 1)))
    command = _pcm_command(path, start_seconds, duration_seconds)
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        creationflags=_creation_flags(),
    )
    waveform: list[float] = []
    frame_rms: list[float] = []
    frame_peaks: list[float] = []
    frame_buffer: list[float] = []
    hum_samples: list[float] = []
    wave_peak = 0.0
    wave_count = 0
    clipped = False
    try:
        assert process.stdout is not None
        while True:
            if cancel_event and cancel_event.is_set():
                process.terminate()
                process.wait(timeout=2)
                raise AnalysisError("Audio analysis was cancelled.")
            chunk = process.stdout.read(64 * 1024)
            if not chunk:
                break
            values = array("h")
            values.frombytes(chunk[: len(chunk) - (len(chunk) % 2)])
            for raw in values:
                normalized = raw / 32768.0
                absolute = abs(normalized)
                wave_peak = max(wave_peak, absolute)
                wave_count += 1
                if wave_count >= wave_samples:
                    waveform.append(min(1.0, wave_peak))
                    wave_peak = 0.0
                    wave_count = 0
                frame_buffer.append(normalized)
                if len(frame_buffer) >= METRIC_FRAME_SAMPLES:
                    square_mean = sum(value * value for value in frame_buffer) / len(frame_buffer)
                    frame_rms.append(math.sqrt(square_mean))
                    frame_peaks.append(max(abs(value) for value in frame_buffer))
                    clipped = clipped or frame_peaks[-1] >= 0.999
                    frame_buffer.clear()
                if len(hum_samples) < HUM_ANALYSIS_SAMPLES:
                    hum_samples.append(normalized)
        if wave_count:
            waveform.append(min(1.0, wave_peak))
        if frame_buffer:
            square_mean = sum(value * value for value in frame_buffer) / len(frame_buffer)
            frame_rms.append(math.sqrt(square_mean))
            frame_peaks.append(max(abs(value) for value in frame_buffer))
            clipped = clipped or frame_peaks[-1] >= 0.999
        return (
            WaveformData(duration=duration_seconds or duration, sample_rate=SAMPLE_RATE, values=tuple(waveform)),
            frame_rms,
            frame_peaks,
            [_dbfs(value) for value in frame_rms],
            clipped,
            hum_samples,
        )
    finally:
        if process.stdout:
            process.stdout.close()
        return_code = process.wait()
        if return_code != 0 and not (cancel_event and cancel_event.is_set()):
            raise AnalysisError("FFmpeg could not extract audio for analysis.")


def _loudness_summary(path: Path, cancel_event: Event | None = None) -> tuple[float | None, float | None]:
    if cancel_event and cancel_event.is_set():
        raise AnalysisError("Audio analysis was cancelled.")
    ffmpeg, _ = binaries()
    command = [
        str(ffmpeg),
        "-hide_banner",
        "-nostdin",
        "-i",
        str(path),
        "-vn",
        "-af",
        "ebur128=framelog=verbose",
        "-f",
        "null",
        "-",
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
    text = f"{completed.stdout}\n{completed.stderr}"
    loudness = re.findall(r"\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS", text)
    peaks = re.findall(r"\bPeak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", text)
    return (float(loudness[-1]) if loudness else None, float(peaks[-1]) if peaks else None)


def extract_waveform(
    path: Path,
    start_seconds: float = 0.0,
    duration_seconds: float | None = None,
    points: int = 1200,
    cancel_event: Event | None = None,
) -> WaveformData:
    duration = duration_seconds or _duration_from_probe(path)
    waveform, _, _, _, _, _ = _stream_pcm(
        path,
        duration,
        start_seconds,
        duration_seconds,
        points,
        cancel_event,
    )
    return waveform


def _waveform_cache_path(path: Path, start_seconds: float, duration_seconds: float | None, points: int) -> Path:
    stat = path.stat()
    identity = f"{path.resolve()}|{stat.st_size}|{stat.st_mtime_ns}|{start_seconds:.3f}|{duration_seconds}|{points}"
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    directory = Path(tempfile.gettempdir()) / "FixSound" / "waveforms"
    directory.mkdir(parents=True, exist_ok=True)
    return directory / f"{digest}.json"


def cached_waveform(
    path: Path,
    start_seconds: float = 0.0,
    duration_seconds: float | None = None,
    points: int = 1200,
    cancel_event: Event | None = None,
) -> WaveformData:
    cache_path = _waveform_cache_path(path, start_seconds, duration_seconds, points)
    try:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
        values = tuple(float(value) for value in payload["values"])
        return WaveformData(float(payload["duration"]), int(payload["sample_rate"]), values)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        pass
    data = extract_waveform(path, start_seconds, duration_seconds, points, cancel_event)
    temporary = cache_path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps({"duration": data.duration, "sample_rate": data.sample_rate, "values": data.values}),
        encoding="utf-8",
    )
    try:
        temporary.replace(cache_path)
    except OSError:
        temporary.unlink(missing_ok=True)
    return data


def analyze_audio(path: Path, points: int = 1200, cancel_event: Event | None = None) -> AudioAnalysis:
    if not path.is_file():
        raise AnalysisError("The selected file does not exist.")
    duration = _duration_from_probe(path)
    waveform, frame_rms, frame_peaks, frame_db, clipping, hum_samples = _stream_pcm(
        path,
        duration,
        points=points,
        cancel_event=cancel_event,
    )
    noise_floor = _percentile(frame_db, 0.2)
    threshold = max(-45.0, (noise_floor or -60.0) + 8.0)
    speech_activity = sum(value > threshold for value in frame_db) / len(frame_db) if frame_db else 0.0
    lufs, true_peak = _loudness_summary(path, cancel_event)
    if lufs is None:
        lufs = _percentile(frame_db, 0.5)
    if true_peak is None and frame_peaks:
        true_peak = _dbfs(max(frame_peaks))
    return AudioAnalysis(
        path=path,
        duration=duration,
        integrated_lufs=lufs,
        true_peak_dbfs=true_peak,
        noise_floor_dbfs=noise_floor,
        speech_activity=speech_activity,
        clipping=clipping,
        hum_frequency=_detect_hum(hum_samples),
        silence_ratio=max(0.0, min(1.0, 1.0 - speech_activity)),
        waveform=waveform,
    )


def clear_analysis_cache() -> None:
    directory = Path(tempfile.gettempdir()) / "FixSound" / "waveforms"
    if directory.exists():
        shutil.rmtree(directory, ignore_errors=True)
