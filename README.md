# Vidterminal

Make MP4 videos from the terminal. Start with one command or describe a storyboard in `.film` or JSON. Use the CLI or MCP for coding agents, or build the optional ncurses++ launcher.

This is the standalone project. Its renderer, DSL, agent tools, templates, tests, and the `ncursespp.h` used by the launcher are all in this folder. It does not need a checkout of ncurses++ or FilmCraft. Python, FFmpeg, and fonts are installed separately; the Supertonic wrapper ships in [`supertonic/`](supertonic/) and needs the optional `supertonic` package.

## Layout

| Path | Contents |
| --- | --- |
| `vidterminal.py` | CLI entry point (`make`, `render`, `check`, `compile`, `inspect`, `template`, `mcp`, `guide`, `effects`, `doctor`, `filmcraft…`) |
| `vidterminal_core/` | Implementation modules: `.film` parser (`film_dsl.py`), native effects (`editor_effects.py`), subtitles (`subtitle_tracks.py`), FilmCraft bridge (`filmcraft_backend.py`), MCP server (`agent_mcp.py`) |
| `docs/` | [DSL reference](docs/DSL.md), [agent guide](docs/LLM.md), [effects](docs/EFFECTS.md), [FilmCraft](docs/FILMCRAFT.md), [parity](docs/PARITY.md) |
| `supertonic/` | Bundled `supertonic_tts.py` narration wrapper |
| `templates/` | Starter storyboards used by `vidterminal template` |
| `tui/` | Optional ncurses++ launcher source and `ncursespp.h` |
| `skills/` | Portable agent skill for clients that support skills |
| `tests/` | Unit, stress, and FilmCraft smoke tests |
| `examples/`, `outputs/`, `engines/` | Local scratch and downloads; not tracked in git |


## Get started

Install Python 3.10+ and FFmpeg with `libx264`. Titles need FFmpeg's `drawtext` filter and a font, gradients need `gradients`, and overlapping transitions need `xfade`. For example, on Arch Linux:

```sh
sudo pacman -S --needed python ffmpeg fontconfig noto-fonts
```

Run these commands from `~/Vidterminal`:

```sh
python3 vidterminal.py doctor
python3 vidterminal.py make 'Hello from the terminal' -o hello.mp4
```

To add speech, use the bundled [`supertonic/supertonic_tts.py`](supertonic/supertonic_tts.py); Vidterminal also falls back to `~/supertonic/supertonic_tts.py`, `PATH`, and `SUPERTONIC_TTS`. Vidterminal runs it without playing audio, with the requested language code and exactly **8 denoising steps**. A custom installation can set `SUPERTONIC_TTS` to the wrapper path and `SUPERTONIC_PYTHON` to its interpreter. Speech is optional, but when requested, synthesis failures stop the render instead of producing an unexpectedly silent video.

```sh
python3 vidterminal.py make 'Bonjour !' \
  --say 'Bienvenue dans cette vidéo.' --lang fr -o bonjour.mp4
```

`make` also accepts `--say-file` for longer scripts, `--voice`, `--bg`, and `--duration`. Use a `font` in a storyboard if the default system font does not cover your title's script. Title rendering does not automatically wrap lines; insert `\n` as needed.

## Interactive ncurses++ launcher

If you'd rather use a menu, build it from the repository root with `make` and either `tcc` or `gcc` (`base-devel` on Arch, with `tcc` optional):

```sh
make
./vidterminal-tui
```

The launcher includes the repository's [`tui/ncursespp.h`](tui/ncursespp.h) directly; it doesn't link to system ncurses. Choose **Make a quick video**, **Render a storyboard**, **Check rendering tools**, or **Open FilmCraft editor** using the arrow keys or the numbered shortcuts. After you make a selection, it restores your terminal and hands off to the same `vidterminal.py` CLI, so you see errors and progress in the usual terminal. Relative paths start from the directory you launched it in. Keep the built launcher next to `vidterminal.py`.

## Ask a coding agent for a video

Install the CLI once, then tell your coding agent what to make. For example: **“Make a short narrated video introducing this project. Use Vidterminal and give me the finished MP4.”** The agent turns your brief into a [`.film` script](docs/DSL.md), checks it, and renders the video. The renderer does not call an LLM or generate footage; the agent supplies the script and any local assets. Agents can use shell commands or the optional [MCP adapter](docs/LLM.md).

```sh
make install-cli  # links vidterminal into ~/.local/bin
vidterminal template --format film > storyboard.film
vidterminal check storyboard.film
vidterminal render storyboard.film -o movie.mp4 --json
```

If `~/.local/bin` isn't on your `PATH`, use `python3 vidterminal.py` instead. Existing JSON storyboards still work. Use `vidterminal compile storyboard.film` to see the equivalent JSON.

## Storyboards

The storyboard's `width` and `height` are the working canvas. By default, a canvas that fits within 1280×720 is exported at **720p** using nearest-neighbor scaling, so pixel art and terminal graphics keep crisp edges. The export preserves the aspect ratio with black bars when needed. Larger canvases keep their original size unless you choose a preset. Use `--export-size 1080p` for a different standard size or `--export-size native` to keep the working canvas dimensions. You can also set `"export_size"` in the storyboard or pass `export_size=` to `render()`.

Use `template --narrated` for a multilingual example. See the [agent guide](docs/LLM.md) for the fields and automation workflow, or run `effects` for the live catalog. Media paths in a file-based storyboard are relative to that file. `render -` reads JSON from stdin and resolves media paths from the working directory. The output path is always relative to the working directory unless absolute. Rendering can replace an existing output MP4, but only after a successful render. Pass `--workdir DIR` to retain intermediates in a unique subfolder, or `-v` for tool commands and diagnostics on stderr.

The Python API has no third-party Python dependencies:

```python
from vidterminal import render

render({"scenes": [{"title": "Chapter One", "duration": 3}]}, "chapter.mp4")
```

## Captions and editing

Add `captions auto` before the first scene to caption Supertonic narration. For exact timing, add commands like `caption 500ms 2s "[Music starts]"` inside a scene, or import a UTF-8 SRT with `subtitle "captions.srt"`. Choose a selectable subtitle track (`soft`), `burn` them into the video, or use `both`. Add `--srt captions.srt` to export a separate subtitle file. Burned captions require FFmpeg's `subtitles` filter (libass).

```sh
vidterminal template --format film > storyboard.film
vidterminal render storyboard.film -o outputs/demo.mp4 --srt outputs/demo.srt --json
```

The [DSL guide](docs/DSL.md) also covers source trimming and playback speed, picture-in-picture, animated overlays, timed titles and lower thirds, sound clips, grading, transitions, and MP4 chapters. See [native effects](docs/EFFECTS.md) for the FilmCraft-inspired effects that render directly in `.film`, or `vidterminal effects` for the machine-readable video, audio and overlay catalogs.

## FilmCraft engine (optional)

Use [the FilmCraft backend](docs/FILMCRAFT.md) for native `.fcproj` timelines, advanced editing, upstream effects, and the FilmCraft desktop interface. Run `vidterminal filmcraft-status` to check the engine, and `vidterminal filmcraft commands --json` to discover what your installed version supports. The standalone `.film` renderer still works without FilmCraft. See the [parity tracker](docs/PARITY.md) for what is native, delegated, or still missing.

## Effects and scope

The design follows [Kdenlive's MLT overview](https://github.com/KDE/kdenlive/blob/master/dev-docs/mlt-intro.md): separate sources, effects, transitions, and export. The effect catalog takes cues from Kdenlive's [video fades](https://github.com/KDE/kdenlive/blob/master/data/effects/fade_to_black.xml), [greyscale](https://github.com/KDE/kdenlive/blob/master/data/effects/greyscale.xml), [audio fades](https://github.com/KDE/kdenlive/blob/master/data/effects/fadein.xml), and [volume](https://github.com/KDE/kdenlive/blob/master/data/effects/volume.xml). Vidterminal implements its own presets on FFmpeg; it doesn't import or export Kdenlive projects or load Kdenlive plugins.

The agent workflow is inspired by [FilmCraft's CLI and MCP interface](https://github.com/storytold/filmcraft#built-for-agents). Vidterminal uses its own `.film` language and FFmpeg renderer, not FilmCraft's engine or project files.

The standalone `.film` renderer is a linear storyboard renderer, not an interactive timeline editor. A project supports up to 64 scenes. Cuts use a stream-copy fast path; overlapping transitions re-encode the joined picture. Render long or complex productions in sections. Use trusted media files.

## Tests

```sh
make test
make stress
```

The stress suite runs up to three renders at once. It exercises 64-scene cuts and transitions, a 1080p timeline, and mixing 16 fixture narration clips with looping music. It checks per-frame timestamps, track lengths, full decode, and rejection of a 65-scene project. The narration fixture tests the renderer and Supertonic CLI arguments without loading the speech model.

`tests/stress_film.py` builds a separate 64-scene project that combines stacked effects, trimmed and retimed video, keyed overlays, audio mixing, chapters, and imported, manual, and narration captions. It writes the fixtures into the untracked `examples/` folder. `make stress-film` generates its synthetic media, renders it using a fixed speech fixture, and verifies the MP4 and SRT in `outputs/`. The fixture is a tone, not speech, and writes `outputs/stress-test-fixture.mp4` and `.srt`. To run the same checks with the installed Supertonic model and write `outputs/stress-test.mp4` and `.srt`, use `python3 tests/stress_film.py --real-speech`. To just render the project after generating assets:

```sh
python3 tests/stress_film.py --prepare-only
vidterminal render examples/stress-test.film -o outputs/stress-test.mp4 --srt outputs/stress-test.srt --json
```
