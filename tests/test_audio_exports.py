from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.fixsound.core.audio_processor import AudioProcessor, MediaProcessor, build_audio_export_command
from src.fixsound.core.ffmpeg import binaries
from src.fixsound.core.media import AudioExportRequest, inspect_media
from src.fixsound.core.models import AudioSettings
from src.fixsound.core.presets import VOICEOVER_PROFILES


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is not installed")
class AudioExportTests(unittest.TestCase):
    def _make_audio(self, folder: Path) -> Path:
        ffmpeg, _ = binaries()
        source = folder / "voice source.wav"
        result = subprocess.run(
            [str(ffmpeg), "-y", "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000", "-t", "1.4", "-c:a", "pcm_s16le", str(source)],
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return source

    def _make_video(self, folder: Path) -> Path:
        ffmpeg, _ = binaries()
        source = folder / "video source.mp4"
        result = subprocess.run(
            [
                str(ffmpeg), "-y", "-f", "lavfi", "-i", "color=c=black:s=320x240:r=24",
                "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000", "-t", "1.4",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(source),
            ],
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return source

    def test_inspect_media_accepts_audio_only_sources(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = self._make_audio(Path(directory))
            asset = inspect_media(source)
            self.assertEqual(asset.kind, "audio")
            self.assertFalse(asset.info.has_video)
            self.assertTrue(asset.info.has_audio)

    def test_audio_command_uses_24_bit_wav_or_320k_mp3(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "speech.wav"
            source.touch()
            settings = AudioSettings(engine="ffmpeg")
            wav = build_audio_export_command(AudioExportRequest(source, audio_format="wav", settings=settings), Path(directory) / "out.wav")
            mp3 = build_audio_export_command(AudioExportRequest(source, audio_format="mp3", settings=settings), Path(directory) / "out.mp3")
            self.assertIn("pcm_s24le", wav)
            self.assertIn("libmp3lame", mp3)
            self.assertIn("320k", mp3)

    def test_audio_to_wav_and_mp3_are_created_without_overwriting_source(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = self._make_audio(folder)
            source_size = source.stat().st_size
            settings = AudioSettings(engine="ffmpeg", loudnorm=False)
            wav_request = AudioExportRequest(source, audio_format="wav", settings=settings)
            wav_result = AudioProcessor().process(wav_request)
            mp3_result = AudioProcessor().process(AudioExportRequest(source, audio_format="mp3", settings=settings))
            try:
                self.assertTrue(wav_result.output_path.is_file())
                self.assertTrue(mp3_result.output_path.is_file())
                self.assertNotEqual(wav_result.output_path, source)
                self.assertNotEqual(mp3_result.output_path, source)
                self.assertEqual(source.stat().st_size, source_size)
            finally:
                wav_result.output_path.unlink(missing_ok=True)
                mp3_result.output_path.unlink(missing_ok=True)

    def test_professional_audio_export_uses_bundled_engine_and_loudness_stage(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = self._make_audio(folder)
            result = AudioProcessor().process(
                AudioExportRequest(source, audio_format="wav", settings=VOICEOVER_PROFILES[0].settings)
            )
            try:
                self.assertEqual(result.engine, "deepfilter")
                self.assertTrue(result.output_path.is_file())
            finally:
                result.output_path.unlink(missing_ok=True)

    def test_video_to_audio_dispatches_through_media_processor(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = self._make_video(Path(directory))
            output = Path(directory) / "speech export.mp3"
            result = MediaProcessor().export(
                AudioExportRequest(source, audio_format="mp3", output_path=output, settings=AudioSettings(engine="ffmpeg", loudnorm=False))
            )
            try:
                self.assertEqual(result.output_kind, "audio")
                self.assertEqual(result.format, "mp3")
                self.assertTrue(output.is_file())
            finally:
                output.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
