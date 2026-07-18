# FixSound Studio

FixSound Studio is a local Windows desktop application for professional human-speech
and voiceover enhancement. It works offline at runtime and never uploads media.

## Development

~~~powershell
py -3.14 -m pip install -r requirements.txt
$env:PYTHONPATH = (Get-Location).Path
py -3.14 -m unittest discover -s tests -v
py -3.14 src\fixsound\app.py
~~~

The app supports both:

- `python src\fixsound\app.py`
- `python -m fixsound` when `src` is on `PYTHONPATH`

For development, FFmpeg can be installed on `PATH`, or the bundled binaries can
be placed in `vendor\ffmpeg`.

## Supported workflow

1. Import a WAV, MP3, FLAC, M4A, AAC, MP4, MKV, MOV, AVI or WebM file.
2. Review the audio diagnosis and waveform.
3. Choose Voiceover Natural, Voiceover Broadcast, Clean Interview, Strong Noise Repair,
   Speech clarity, or Auto Enhance.
4. Drag over the waveform to choose a preview section.
5. Listen to Original, Enhanced, or A/B comparison.
6. Export an enhanced WAV, MP3, or MP4 video.

Audio output defaults:

- WAV: 48 kHz PCM 24-bit.
- MP3: 320 kbps.
- Video: MP4 with copied video and AAC 192 kbps audio.

The source is never overwritten. If an output name already exists, FixSound adds
an automatic counter such as `_enhanced_2`.

## Processing

The professional mode uses the pinned DeepFilterNet Windows engine bundled in
`vendor\speech\\`. FFmpeg remains available as a fast local fallback. The
professional voice chain includes adaptive denoising, hum removal, speech EQ,
dynamic EQ, dialogue enhancement, de-essing, compression, speech normalization,
two-pass loudness normalization and true-peak limiting.

No model or binary is downloaded during application runtime.

## Windows release

~~~powershell
.\build\build_windows.ps1
~~~

The build script requires:

- `vendor\ffmpeg\ffmpeg.exe`
- `vendor\ffmpeg\ffprobe.exe`
- `vendor\speech\deep-filter.exe`

It creates a self-contained `dist\FixSound` folder. Pass `-Installer` when Inno
Setup is installed to additionally create `release\FixSound-Setup-*.exe`.

Keep the FFmpeg and DeepFilterNet license files beside their bundled binaries.
