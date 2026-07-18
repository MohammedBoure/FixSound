from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.fixsound.core.filters import build_filter_chain
from src.fixsound.core.models import AudioSettings, MediaInfo
from src.fixsound.core.presets import PRESETS
from src.fixsound.core.processor import build_ffmpeg_command, output_path_for


class CoreTests(unittest.TestCase):
    def test_every_preset_builds_a_non_empty_filter_graph(self) -> None:
        for preset in PRESETS:
            chain = build_filter_chain(preset.settings)
            self.assertTrue(chain)
            self.assertNotIn("None", chain)

    def test_empty_settings_are_valid_and_use_anull(self) -> None:
        self.assertEqual(build_filter_chain(AudioSettings(loudnorm=False)), "anull")

    def test_invalid_frequency_order_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_filter_chain(AudioSettings(highpass_hz=1000, lowpass_hz=500))

    def test_output_never_overwrites_source_and_uses_mp4(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "فيديو test.mkv"
            source.touch()
            first = output_path_for(source)
            self.assertEqual(first.name, "فيديو test_enhanced.mp4")
            first.touch()
            second = output_path_for(source)
            self.assertEqual(second.name, "فيديو test_enhanced_2.mp4")
            self.assertNotEqual(source, second)

    def test_command_keeps_unicode_paths_as_argument_values(self) -> None:
        source = Path("C:/media/فيديو test.mkv")
        output = Path("C:/media/فيديو test_enhanced.mp4")
        command = build_ffmpeg_command(source, output, AudioSettings(), Path("ffmpeg.exe"))
        self.assertIn(str(source), command)
        self.assertIn(str(output), command)
        self.assertIn("-c:v", command)
        self.assertIn("copy", command)

    def test_media_info_parses_streams_and_duration(self) -> None:
        info = MediaInfo.from_probe(
            Path("video.mp4"),
            {
                "format": {"duration": "12.5"},
                "streams": [
                    {"codec_type": "video", "width": 1280, "height": 720, "codec_name": "h264"},
                    {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2},
                ],
            },
        )
        self.assertTrue(info.has_video)
        self.assertTrue(info.has_audio)
        self.assertEqual(info.duration_text, "00:13")
        self.assertEqual(info.sample_rate, 48000)


if __name__ == "__main__":
    unittest.main()

