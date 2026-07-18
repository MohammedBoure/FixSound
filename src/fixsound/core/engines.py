from __future__ import annotations

import os
import subprocess
import sys
import time
from abc import ABC, abstractmethod
from pathlib import Path
from threading import Event
from typing import Callable

from .ffmpeg import _creation_flags, binaries
from .models import AudioSettings, EngineStatus


ProgressCallback = Callable[[float], None]
MessageCallback = Callable[[str], None]


class EngineError(RuntimeError):
    """Raised when a speech-enhancement engine fails."""


class EngineUnavailable(EngineError):
    """Raised when an optional speech engine is not bundled."""


class NoiseEngine(ABC):
    name = "unknown"

    @abstractmethod
    def is_available(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def diagnostics(self) -> EngineStatus:
        raise NotImplementedError

    @abstractmethod
    def version(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def process_audio(
        self,
        input_wav: Path,
        output_dir: Path,
        settings: AudioSettings,
        progress: ProgressCallback | None = None,
        message: MessageCallback | None = None,
        cancel_event: Event | None = None,
    ) -> Path:
        raise NotImplementedError

    def cancel(self) -> None:
        """Reserved for engines with a persistent worker process."""


def _speech_directories() -> list[Path]:
    directories: list[Path] = []
    configured = os.environ.get("FIXSOUND_SPEECH_DIR")
    if configured:
        directories.append(Path(configured))
    if hasattr(sys, "_MEIPASS"):
        directories.append(Path(sys._MEIPASS) / "vendor" / "speech")
    directories.append(Path(sys.executable).resolve().parent / "vendor" / "speech")
    project_root = Path(__file__).resolve().parents[3]
    directories.append(project_root / "vendor" / "speech")
    return directories


class DeepFilterEngine(NoiseEngine):
    name = "deepfilter"

    def __init__(self, binary_path: Path | None = None) -> None:
        self.binary_path = binary_path or self._locate_binary()

    @staticmethod
    def _locate_binary() -> Path | None:
        for directory in _speech_directories():
            candidate = directory / "deep-filter.exe"
            if candidate.is_file():
                return candidate
        return None

    def is_available(self) -> bool:
        return self.binary_path is not None and self.binary_path.is_file()

    def version(self) -> str:
        if not self.is_available():
            return "unavailable"
        assert self.binary_path is not None
        try:
            completed = subprocess.run(
                [str(self.binary_path), "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=_creation_flags(),
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return "unknown"
        return (completed.stdout or completed.stderr).strip().splitlines()[0] if (completed.stdout or completed.stderr).strip() else "unknown"

    def diagnostics(self) -> EngineStatus:
        if not self.is_available():
            return EngineStatus(self.name, False, "unavailable", "DeepFilterNet is not bundled.")
        return EngineStatus(self.name, True, self.version(), f"Using {self.binary_path}")

    def process_audio(
        self,
        input_wav: Path,
        output_dir: Path,
        settings: AudioSettings,
        progress: ProgressCallback | None = None,
        message: MessageCallback | None = None,
        cancel_event: Event | None = None,
    ) -> Path:
        if not self.is_available():
            raise EngineUnavailable("DeepFilterNet is not bundled with this installation.")
        if not input_wav.is_file():
            raise EngineError("The extracted input audio does not exist.")
        output_dir.mkdir(parents=True, exist_ok=True)
        assert self.binary_path is not None
        attenuation_limit = max(4.0, min(100.0, settings.effective_noise_strength * 100.0))
        command = [
            str(self.binary_path),
            "--compensate-delay",
            "--atten-lim-db",
            f"{attenuation_limit:.1f}",
            "-o",
            str(output_dir),
        ]
        if settings.effective_noise_strength >= 0.72:
            command.extend(["--pf", "--pf-beta", "0.04"])
        command.append(str(input_wav))
        if message:
            message("Removing speech noise with DeepFilterNet...")
        process = subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_creation_flags(),
        )
        try:
            while process.poll() is None:
                if cancel_event and cancel_event.is_set():
                    process.terminate()
                    try:
                        process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.kill()
                    raise EngineError("Speech enhancement was cancelled.")
                if progress:
                    progress(0.5)
                time.sleep(0.25)
        except subprocess.TimeoutExpired:
            pass
        stderr = process.communicate()[1] or ""
        if process.returncode != 0:
            raise EngineError(stderr.strip() or f"DeepFilterNet exited with code {process.returncode}.")
        expected = output_dir / input_wav.name
        if expected.is_file() and expected.stat().st_size > 0:
            if progress:
                progress(1.0)
            return expected
        candidates = sorted(output_dir.glob("*.wav"), key=lambda item: item.stat().st_mtime_ns, reverse=True)
        if candidates and candidates[0].stat().st_size > 0:
            if progress:
                progress(1.0)
            return candidates[0]
        raise EngineError("DeepFilterNet completed without creating an enhanced WAV file.")


class FfmpegSpeechEngine(NoiseEngine):
    name = "ffmpeg"

    def is_available(self) -> bool:
        try:
            binaries()
            return True
        except Exception:
            return False

    def version(self) -> str:
        try:
            ffmpeg, _ = binaries()
            completed = subprocess.run(
                [str(ffmpeg), "-version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=_creation_flags(),
                timeout=5,
                check=False,
            )
            return (completed.stdout or "").splitlines()[0] if completed.stdout else "unknown"
        except (OSError, subprocess.TimeoutExpired):
            return "unknown"

    def diagnostics(self) -> EngineStatus:
        available = self.is_available()
        return EngineStatus(self.name, available, self.version() if available else "unavailable", "FFmpeg filter fallback")

    def process_audio(
        self,
        input_wav: Path,
        output_dir: Path,
        settings: AudioSettings,
        progress: ProgressCallback | None = None,
        message: MessageCallback | None = None,
        cancel_event: Event | None = None,
    ) -> Path:
        if not self.is_available():
            raise EngineUnavailable("FFmpeg is not available.")
        from .filters import build_filter_chain

        output_dir.mkdir(parents=True, exist_ok=True)
        output = output_dir / f"{input_wav.stem}_ffmpeg.wav"
        ffmpeg, _ = binaries()
        command = [
            str(ffmpeg),
            "-hide_banner",
            "-nostdin",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(input_wav),
            "-af",
            build_filter_chain(settings),
            "-c:a",
            "pcm_s16le",
            "-ar",
            "48000",
            str(output),
        ]
        if message:
            message("Applying the fast FFmpeg speech filters...")
        process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=_creation_flags())
        while process.poll() is None:
            if cancel_event and cancel_event.is_set():
                process.terminate()
                raise EngineError("Speech enhancement was cancelled.")
            if progress:
                progress(0.5)
            time.sleep(0.25)
        stderr = process.communicate()[1] or b""
        if process.returncode != 0:
            raise EngineError(stderr.decode("utf-8", errors="replace").strip() or "FFmpeg filter processing failed.")
        if not output.is_file() or output.stat().st_size == 0:
            raise EngineError("FFmpeg completed without creating an enhanced WAV file.")
        if progress:
            progress(1.0)
        return output


def available_engines() -> tuple[NoiseEngine, ...]:
    return (DeepFilterEngine(), FfmpegSpeechEngine())


def resolve_engine(settings: AudioSettings) -> tuple[NoiseEngine, str | None]:
    settings.validate()
    deepfilter = DeepFilterEngine()
    ffmpeg = FfmpegSpeechEngine()
    if settings.engine == "ffmpeg":
        return ffmpeg, None
    if settings.engine == "deepfilter":
        if deepfilter.is_available():
            return deepfilter, None
        return ffmpeg, "DeepFilterNet is unavailable; the fast FFmpeg fallback is being used."
    if deepfilter.is_available():
        return deepfilter, None
    return ffmpeg, "DeepFilterNet is unavailable; the fast FFmpeg fallback is being used."
