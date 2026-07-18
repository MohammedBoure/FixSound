# FixSound

FixSound is a local Windows desktop application for improving noisy video audio.
It uses FFmpeg filters and does not upload media or require an internet connection
at runtime.

## Development

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m fixsound
```

For development, `ffmpeg.exe` and `ffprobe.exe` can be installed on `PATH`.
For a release build, copy an LGPL-compatible FFmpeg build into
`vendor\\ffmpeg\\` and keep its license files there. The Windows build script
then embeds both binaries in the application bundle.

## Windows release

```powershell
.\\build\\build_windows.ps1
```

The script creates a self-contained `dist\\FixSound` folder. Pass `-Installer`
when Inno Setup is installed to additionally create an installer in `release\\`.

## Supported workflow

1. Select or drag a video into the application.
2. Choose a preset such as Speech clarity or Strong denoise.
3. Optionally enable advanced settings and tune the filters.
4. Press Improve audio.

The source video is never overwritten. The result is written beside it with an
`_enhanced` suffix and an MP4/AAC-compatible output.

