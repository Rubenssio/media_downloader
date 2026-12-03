import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from youtube.downloader import (
    _video_encoding_options,
    download_audio_with_ytdlp,
)


class DownloadAudioWithYtDlpTests(unittest.TestCase):
    def test_none_minimum_allows_size_limit_retry(self):
        with tempfile.TemporaryDirectory() as download_dir:
            with (
                patch("youtube.downloader.YoutubeDL") as youtube_dl,
                patch("youtube.downloader.subprocess.run") as run,
                patch(
                    "youtube.downloader.os.path.getsize",
                    side_effect=[2_000_000, 500_000],
                ),
                patch("youtube.downloader.move_to_final_location"),
            ):
                ydl = youtube_dl.return_value.__enter__.return_value
                ydl.extract_info.return_value = {
                    "title": "test",
                    "duration": 1,
                }
                ydl.prepare_filename.return_value = str(
                    Path(download_dir) / "source.webm"
                )

                result = download_audio_with_ytdlp(
                    video_url="https://example.com/audio",
                    download_dir=download_dir,
                    max_file_size_mb=1,
                    minimum_audio_bitrate_kbps=None,
                )

        self.assertEqual(result, str(Path(download_dir) / "test.mp3"))
        bitrates = [
            call.args[0][call.args[0].index("-b:a") + 1]
            for call in run.call_args_list
        ]
        self.assertEqual(bitrates, ["192k", "86k"])


class VideoEncodingOptionsTests(unittest.TestCase):
    def test_none_minimum_uses_encoder_floor(self):
        stream = SimpleNamespace(resolution="720p", bitrate=1_000_000)

        options = _video_encoding_options(
            video_stream=stream,
            audio_stream=stream,
            max_file_size_mb=10,
            minimum_resolution="144p",
            minimum_video_bitrate_kbps=50,
            minimum_audio_bitrate_kbps=None,
        )

        self.assertEqual(options["minimum_audio_bitrate_kbps"], 8)


if __name__ == "__main__":
    unittest.main()
