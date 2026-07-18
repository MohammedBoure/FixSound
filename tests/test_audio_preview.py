from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.fixsound.core.ffmpeg import binaries
from src.fixsound.core.models import AudioSettings, PreviewRequest
from src.fixsound.core.preview import remove_preview, render_preview


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is not installed")
class AudioPreviewTests(unittest.TestCase):
    def test_original_and_enhanced_preview_accept_audio_only_source(self) -> None:
        ffmpeg, _ = binaries()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "preview voice.wav"
            created = subprocess.run(
                [str(ffmpeg), "-y", "-f", "lavfi", "-i", "sine=frequency=250:sample_rate=48000", "-t", "1.5", "-c:a", "pcm_s16le", str(source)],
                capture_output=True,
                check=False,
            )
            self.assertEqual(created.returncode, 0, created.stderr.decode(errors="replace"))
            settings = AudioSettings(engine="ffmpeg", loudnorm=False)
            original = render_preview(PreviewRequest(source, 0.2, 1.0, settings, "original"))
            enhanced = render_preview(PreviewRequest(source, 0.2, 1.0, settings, "enhanced"))
            try:
                self.assertTrue(original.is_file())
                self.assertTrue(enhanced.is_file())
                self.assertNotEqual(original, enhanced)
            finally:
                remove_preview(original)
                remove_preview(enhanced)


if __name__ == "__main__":
    unittest.main()
