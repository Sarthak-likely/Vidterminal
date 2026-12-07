# Vidterminal for agents

When the user asks for a video, write a [`.film` storyboard](DSL.md), render it, and return the path to the finished MP4. The agent interprets the brief; Vidterminal takes a deterministic storyboard, not a natural-language prompt. No GUI or model API key is needed. Any shell-capable agent can run `vidterminal`, or `python3 ~/Vidterminal/vidterminal.py` if it is not installed. For a single card, `vidterminal make 'Title' --say 'Script' --lang en -o video.mp4 --json` also works.

1. Run `vidterminal doctor` if you need to check dependencies. `ready` only confirms the basic MP4 toolchain, not the TTS model or optional filters.
2. Run `vidterminal guide` for the DSL and `vidterminal effects` for supported presets. `vidterminal template --format film --narrated` prints a starting point. Do not generate raw FFmpeg syntax. Use local assets supplied by the user or generated backgrounds and titles.
3. Run `vidterminal check project.film` and fix any errors. Then run `vidterminal render project.film -o movie.mp4 --json`. Read the returned `output` path and give it to the user. Errors exit nonzero; progress and warnings go to stderr.

For repositories outside Vidterminal, explicitly ask the agent to use Vidterminal, or copy the [portable agent skill](../skills/vidterminal/SKILL.md) into a skill directory supported by your client. Different clients discover skills in different locations.

For native `.fcproj` edits or FilmCraft-only features, use [the FilmCraft engine](FILMCRAFT.md), not invented `.film` directives. Run `vidterminal filmcraft-status`, discover commands with `vidterminal filmcraft commands --json`, and inspect the native project before editing.

### MCP (optional)

For clients that support local MCP servers, add a **stdio** server with command `vidterminal` and args `["mcp"]`. Here is the common `mcpServers` format; adapt it to your client's config. Use the absolute launcher path if the client doesn't inherit your terminal's `PATH`.

```json
{"mcpServers":{"vidterminal":{"command":"vidterminal","args":["mcp"]}}}
```

- `vidterminal_guide`: syntax and effect catalog.
- `vidterminal_check`: `{"script":"scene \"Hello\" 2s"}`. Provide `base_dir` if the script references relative assets.
- `vidterminal_inspect`: same inputs; returns known frame ranges, scene layers, and export size. Auto-duration narration and dependent start frames are `null` until render.
- `vidterminal_render`: `{"script":"scene \"Hello\" 2s","output":"/absolute/path/hello.mp4"}`. Pass an optional `srt` path to also export captions. Relative paths use `base_dir`, or the server's working directory if omitted. The output is local to the server and may replace existing files. Only enable this adapter for trusted local agents and media.

### JSON and Python automation

Use `vidterminal compile project.film` to get the equivalent JSON. JSON input still works; the existing `template` command defaults to JSON for compatibility. In Python, `render_film(script, out, base_dir=...)` accepts DSL source; `compile_film(script, base_dir=...)` validates and returns a dictionary. Both are available with `from vidterminal import compile_film, render_film` when running Python from the project root.

```json
{
  "width": 1280,
  "height": 720,
  "fps": 30,
  "lang": "en",
  "scenes": [
    {
      "title": "A quick tour",
      "bg": {"type": "gradient", "from": "#10203A", "to": "#493474"},
      "narration": "Welcome to our quick tour.",
      "transition": {"type": "fade", "duration": 0.4}
    },
    {
      "title": "Step one",
      "duration": 4,
      "bg": "#163A34",
      "effects": [{"name": "fade-out", "params": {"duration": 0.6}}]
    }
  ]
}
```

### Fields

| Location | Supported fields |
| --- | --- |
| Project | `scenes` (1–64), working canvas `width`/`height` (even, 64–3840; default 1280×720), `export_size`, `fps` (1–60, default 30), `lang` (default `en`), `font` (optional font file), `audio` (optional). A top-level `music` is shorthand for `audio.music`. |
| `export_size` | `auto` (default) exports canvases that fit inside 1280×720 at 720p and leaves larger canvases unchanged. `native` always keeps the working canvas dimensions. `720p`, `1080p`, `1440p`, and `2160p` target fixed 16:9 sizes. Resizing uses nearest-neighbor and black bars to fit without stretching. `--export-size` or Python `render(..., export_size=...)` overrides the storyboard. |
| Scene | `title`, `texts`, `bg`, `duration`, `effects`, `narration`, `transition`, `captions`, `chapter`, `overlays`, `sounds`. If duration is omitted, fit narration or a video with an explicit `out`; otherwise use 3 seconds. Durations are in seconds and rounded to frames. |
| Caption track | Project-level `captions`: `mode` (`soft`, `burn`, `both`, `off`), `auto` (bool), `lang` (three-letter code), `file` (UTF-8 SRT, absolute timeline), `size` and `margin` (burned caption style). Scene-level `captions` is an array of `{start,end,text}` with scene-relative seconds. Render with `--srt PATH` or `srt=PATH` to retain a separate track. |
| Layers | Scene `overlays`: `{path,type,x,y,x_to,y_to,width,opacity,start,end}`, with `type` defaulting to `image` (also `video`); optional `effects` use the `overlay` catalog exposed by `vidterminal effects`. Scene `sounds`: `{path,at,in,out,volume,effects}`. A scene `chapter` string names a chapter at scene start. |
| `bg` | A hex color string, or an object with `type`: `solid` (`color`), `gradient` (`from`, `to`), `image` or `video` (`path`). Images and clips fit inside the frame with black padding. Video supports source `in`/`out` times, `speed`, and optional `audio: true` with `volume`. It is trimmed or holds its last frame to fill the scene. Embedded audio is off by default. |
| `texts[]` | `text`, optional `size` (pixels), `color` (hex), `bold`, `box` (hex), `start`/`end` (seconds within scene), `x`, `y` (fractions 0–1 from the top left; each omitted axis centers the text). `title` is shorthand for a centered text layer. Video effects apply before text, so text stays sharp and visible over a background fade. Transitions affect the whole scene, including titles. |
| `narration` | Plain string or object with `text`, `lang`, `voice` (default `F2`), `speed` (default `1.05`), `pad_before` (seconds, default `0.35`), `pad_after` (seconds, default `0.5`), `volume` (linear gain, default `1`), `effects`. Supertonic always gets 8 steps. Omit scene `duration` to fit processed speech and padding; an explicit duration can cut off speech. |
| `audio` | `music` (local audio file; loops), `volume` (linear gain, default `0.18`), `effects` (apply to music only). Audio is mixed, peak-limited, and padded or trimmed to the video duration. |
| `effects[]` | An effect name or `{"name":"blur","params":{"sigma":2}}`. The array order is the filter order. Scene `effects` use the video catalog; `narration.effects` and `audio.effects` use the audio catalog. |
| `transition` | A name or `{"type":"wipe-left","duration":0.4}`. This scene transitions **out to the next scene**; default `cut`, default overlap `0.5` seconds for non-cuts. The last scene cannot have an overlap. Each scene must have at least one frame outside its overlaps. Total runtime is scene lengths minus overlaps. Narration follows scene start times and can overlap; adjust padding if voices should not talk over one another. |

Use paths relative to the storyboard's directory (or the working directory for `render -` and default Python API calls). Choose `--lang`/`lang` codes supported by the installed Supertonic version; the wrapper's `--list-voices` lists languages and voices. For builds without the gradient or transition filters, use solid backgrounds and cuts.
