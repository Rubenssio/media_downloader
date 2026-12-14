import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pytubefix.exceptions import RegexMatchError

from youtube.downloader import (
    _video_encoding_options,
    download_audio_with_ytdlp,
    download_video,
)


class DownloadVideoFallbackTests(unittest.TestCase):
    def test_player_parse_error_falls_back_to_ytdlp(self):
        class BrokenYouTube:
            title = "test video"
            length = 10
            author = "test channel"

            @property
            def streams(self):
                raise RegexMatchError(
                    caller="get_initial_function_name",
                    pattern="multiple",
                )

        with tempfile.TemporaryDirectory() as download_dir:
            output_dir = Path(download_dir) / "output"
            info = {
                "duration": 10,
                "requested_formats": [
                    {
                        "height": 720,
                        "vcodec": "avc1",
                        "acodec": "none",
                        "vbr": 1500,
                    },
                    {
                        "vcodec": "none",
                        "acodec": "mp4a",
                        "abr": 128,
                    },
                ],
            }

            with (
                patch(
                    "youtube.downloader.YouTube",
                    return_value=BrokenYouTube(),
                ),
                patch("youtube.downloader.YoutubeDL") as youtube_dl,
                patch("youtube.downloader.merge_video_audio") as merge,
                patch(
                    "youtube.downloader.move_to_final_location"
                ) as move_to_final,
            ):
                ydl = youtube_dl.return_value.__enter__.return_value

                def download_source(*_args, **_kwargs):
                    options = youtube_dl.call_args.args[0]
                    source_path = Path(
                        options["outtmpl"].replace("%(ext)s", "mkv")
                    )
                    source_path.write_bytes(b"source")
                    return info

                ydl.extract_info.side_effect = download_source

                result = download_video(
                    video_url="https://youtube.com/watch?v=test",
                    download_dir=download_dir,
                    final_download_dir=str(output_dir),
                )

        self.assertIsNone(result)
        self.assertEqual(
            youtube_dl.call_args.args[0]["format"],
            "bestvideo+bestaudio/best",
        )
        self.assertEqual(merge.call_count, 1)
        self.assertEqual(
            move_to_final.call_args.args[1],
            str(output_dir / "test video.mp4"),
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
