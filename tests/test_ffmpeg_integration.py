from __future__ import annotations

import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from src.fixsound.core.ffmpeg import binaries
from src.fixsound.core.models import AudioSettings
from src.fixsound.core.processor import VideoProcessor


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is not installed")
class FfmpegIntegrationTests(unittest.TestCase):
    def test_short_video_is_processed_and_source_is_preserved(self) -> None:
        ffmpeg, _ = binaries()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "source clip.mp4"
            command = [
                str(ffmpeg),
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=blue:s=320x240:r=24",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:sample_rate=48000",
                "-t",
                "1.5",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                str(source),
            ]
            created = subprocess.run(command, capture_output=True, check=False)
            self.assertEqual(created.returncode, 0, created.stderr.decode(errors="replace"))
            source_size = source.stat().st_size

            result = VideoProcessor().process(
                source,
                AudioSettings(denoise=8, highpass_hz=60, loudnorm=True),
                cancel_event=threading.Event(),
            )

            self.assertTrue(result.output_path.is_file())
            self.assertGreater(result.output_path.stat().st_size, 0)
            self.assertEqual(source.stat().st_size, source_size)
            self.assertTrue(result.output_path.name.startswith("source clip_enhanced"))


if __name__ == "__main__":
    unittest.main()

