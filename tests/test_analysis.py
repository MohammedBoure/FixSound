from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.fixsound.core.analysis import analyze_audio
from src.fixsound.core.ffmpeg import binaries


@unittest.skipUnless(shutil.which("ffmpeg") or Path("vendor/ffmpeg/ffmpeg.exe").is_file(), "FFmpeg is not installed")
class AnalysisTests(unittest.TestCase):
    def test_analysis_returns_waveform_levels_and_voice_metrics(self) -> None:
        ffmpeg, _ = binaries()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "analysis.wav"
            command = [
                str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                "-t", "1.2", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le",
                "-f", "wav", str(source),
            ]
            created = subprocess.run(command, capture_output=True, check=False)
            self.assertEqual(created.returncode, 0, created.stderr.decode(errors="replace"))
            result = analyze_audio(source, points=48)
            self.assertGreater(result.duration, 1.0)
            self.assertGreater(len(result.waveform.values), 5)
            self.assertGreater(max(result.waveform.values), 0.1)
            self.assertIsNotNone(result.true_peak_dbfs)
            self.assertGreaterEqual(result.speech_activity, 0.0)
            self.assertLessEqual(result.speech_activity, 1.0)


if __name__ == "__main__":
    unittest.main()
