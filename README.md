# Mixxx Preflight

Check a Mixxx playlist or crate before taking audio files to a gig. This independent Windows utility compares library values with tags in the actual files and warns before copying them. Inspired by [Mixxx #15558](https://github.com/mixxxdj/mixxx/issues/15558).

[Windows download](https://github.com/y9295915-pixel/MixxxPreflight/releases/latest) · [中文说明](README.zh-CN.md)

## Use

1. Save your changes and close Mixxx. Extract the ZIP and run MixxxPreflight.exe. The interface is in Chinese. Only use trusted libraries, since the database specifies the paths copied.
2. Choose mixxxdb.sqlite (normally under %LOCALAPPDATA%\Mixxx) and select a playlist or crate. Click 开始检查 to scan.
3. Review 已匹配 (checked fields match), 有差异 (differences), 待核对 (needs review), and 不可导出 (blocks export). Select a row for the source path and details.
4. Click 导出音频和歌单 to copy the original files with numbered names and a relative playlist.m3u8 into a new timestamped folder. A warning defaults to No. Cancel to sync tags manually in Mixxx, close it and rescan. Continuing does not repair missing tags.

The app reads the database and audio without editing them. It rechecks the selected library rows and file stamps before copying. A failed copy can leave completed tracks and unfinished .part files. Keep Mixxx closed during export. This tool runs separately from the built-in export command.

## Scope

MP3 and AIFF use ID3. FLAC and Ogg Vorbis use Vorbis comments. Checks Serato Markers2 hot cue slots 1–8 and positions, textual key and BPM if available. A position difference up to 1 ms is accepted, 1–65 ms above the 1 ms threshold requires review for decoder offset, and larger differences are flagged. BPM tolerance is 0.01. Some other formats such as WAV can be copied with a warning.

Does not validate legacy Markers_, beat grids, loops, cue colors, labels, main cue or hardware compatibility. Matching available fields does not certify the whole track. Tested on generated silence and the Mixxx 2.5 schema, without a live Mixxx or Serato installation. Always audition on the intended equipment. Windows executable is unsigned.

## Build and test

Run from the repository root with Python 3.11 and Tk. Run `python app.py` directly or use `python build.py` with PyInstaller 6.22.3 installed to produce dist/MixxxPreflight.exe. The bundled Mutagen wheel contains its Python sources.

Use FFmpeg on PATH and save this [Mixxx 2.5 schema.xml](https://raw.githubusercontent.com/mixxxdj/mixxx/84ac524bf79d64985d3578afa90f737a477bfe99/res/schema.xml) locally. The optional Windows executable test uses pywin32, the default keyboard focus order and an interactive desktop. Leave the test window focused.

```text
python test_edges.py
python -X utf8 test.py schema.xml
python -X utf8 test.py schema.xml dist/MixxxPreflight.exe
```

## License

Copyright 2026 y9295915-pixel. Released under GNU GPL version 2 or later (GPL-2.0-or-later), without warranty. See COPYING. Includes [Mutagen 1.47.0](https://pypi.org/project/mutagen/1.47.0/) by the Mutagen contributors under GPL-2.0-or-later. Runtime notices are in licenses. The release ZIP includes application and Mutagen sources. No Mixxx binaries, music or personal libraries are distributed.
