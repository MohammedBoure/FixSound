from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.fixsound.core.ffmpeg import binaries
from src.fixsound.core.filters import build_filter_chain
from src.fixsound.core.loudness import LoudnessStats, build_loudnorm_filter, measure_loudness
from src.fixsound.core.models import AudioSettings
from src.fixsound.core.presets import VOICEOVER_PROFILES


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is not installed")
class VoiceoverTests(unittest.TestCase):
    def _make_audio(self, folder: Path) -> Path:
        ffmpeg, _ = binaries()
        source = folder / "voiceover source.wav"
        result = subprocess.run(
            [str(ffmpeg), "-y", "-f", "lavfi", "-i", "sine=frequency=260:sample_rate=48000", "-t", "1.2", "-c:a", "pcm_s16le", str(source)],
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return source

    def test_voiceover_profiles_build_distinct_professional_graphs(self) -> None:
        natural = build_filter_chain(VOICEOVER_PROFILES[0].settings)
        broadcast = build_filter_chain(VOICEOVER_PROFILES[1].settings)
        self.assertIn("dialoguenhance", natural)
        self.assertIn("adynamicequalizer", natural)
        self.assertIn("speechnorm", natural)
        self.assertIn("deesser", broadcast)
        self.assertIn("loudnorm", broadcast)
        self.assertNotEqual(natural, broadcast)

    def test_loudnorm_two_pass_filter_contains_measured_values(self) -> None:
        stats = LoudnessStats(-22.0, -4.0, 5.0, -32.0, 6.0)
        chain = build_loudnorm_filter(-16.0, -1.5, 8.0, stats)
        self.assertIn("measured_I=-22", chain)
        self.assertIn("measured_TP=-4", chain)
        self.assertIn("linear=true", chain)

    def test_loudness_measurement_returns_stats_for_real_audio(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = self._make_audio(Path(directory))
            stats = measure_loudness(source)
            self.assertIsInstance(stats.input_i, float)
            self.assertIsInstance(stats.target_offset, float)

    def test_professional_graph_runs_through_bundled_ffmpeg(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = self._make_audio(folder)
            output = folder / "processed.wav"
            ffmpeg, _ = binaries()
            result = subprocess.run(
                [str(ffmpeg), "-y", "-i", str(source), "-af", build_filter_chain(VOICEOVER_PROFILES[0].settings), "-ar", "48000", "-c:a", "pcm_s16le", str(output)],
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            self.assertTrue(output.is_file())


if __name__ == "__main__":
    unittest.main()
