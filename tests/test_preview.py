from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.fixsound.core.models import AudioSettings
from src.fixsound.core.preview import render_audio_preview, remove_preview
from src.fixsound.core.ffmpeg import binaries


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is not installed")
class PreviewTests(unittest.TestCase):
    def test_preview_renders_only_the_requested_audio_section(self) -> None:
        ffmpeg, _ = binaries()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "preview source.mp4"
            created = subprocess.run(
                [
                    str(ffmpeg), "-y", "-f", "lavfi", "-i", "color=c=black:s=320x240:r=24",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(source),
                ],
                capture_output=True,
                check=False,
            )
            self.assertEqual(created.returncode, 0, created.stderr.decode(errors="replace"))
            preview = render_audio_preview(source, AudioSettings(denoise=10, loudnorm=True), 0.5, 1.0)
            try:
                self.assertTrue(preview.is_file())
                self.assertGreater(preview.stat().st_size, 1000)
            finally:
                remove_preview(preview)
            self.assertFalse(preview.exists())


if __name__ == "__main__":
    unittest.main()

