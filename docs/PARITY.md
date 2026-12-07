# FilmCraft parity tracker

**Target:** The public feature families in [FilmCraft's README](https://github.com/storytold/filmcraft) and [agent command guide](https://github.com/storytold/filmcraft/blob/main/docs/agents.md). FilmCraft parity is not the same as Premiere Pro parity. Engine-backed availability does not mean the feature exists in `.film`, was individually tested, or is available in every FilmCraft release.

| Feature area | Standalone `.film` | Through the optional FilmCraft backend | Next standalone milestone |
|---|---|---|---|
| Timeline and media | Sequential scenes, trim/speed, transitions, overlays and scene audio | Native bins, freeform multitrack timelines, trim modes, nested sequences, multicam and markers | A frame-addressed multitrack model with gaps, overlapping clips, and reusable bins |
| Motion and effects | Timed overlays and text, linear overlay motion, [native FilmCraft-inspired effects](EFFECTS.md), chroma/color/luma keying on overlays | FilmCraft effect catalog, animation parameters, keyframes and interpolation | General keyframe curves, reusable motion/effect presets |
| Color | Grading, exposure, temperature, RGB curves, tint, levels and `.cube` LUTs | FilmCraft color toolset, grading, LUTs and scopes | LUT application and shot matching with reproducible color metadata |
| Sound | Narration, music, layered clip audio and per-clip filters | Track mixer, routing, metering and automation | Multiple named buses, audio crossfades and gain curves |
| Titles and captions | Timed text, soft/burned SRT, approximate TTS cues, chapters | Native graphics and captions through FilmCraft's engine and UI | Caption tracks by language, additional formats and edit-friendly interchange |
| Projects and interchange | `.film` and JSON | Native `.fcproj`; interchange formats supported by the installed upstream version | Non-destructive `.film` to native handoff of clips, placement, captions and effects |
| Export and preview | FFmpeg MP4, resolution presets, SRT sidecar, preflight frame-range inspection | Native export presets, frame previews, delivery formats and queues | Native `.film` frame/range preview, export presets and job status |
| User and agent interfaces | ncurses++ launcher, CLI, Python, stateless MCP | Upstream desktop plus live or headless upstream MCP/CLI | Stateful `.film` session, inspectable editing commands and queued/cancelable export |

To mark a feature **verified**, add a reproducible fixture and check a rendered frame, audio output, or saved project state. A discovered command alone is evidence of availability, not of correct output. For the first backend acceptance test, create an `.fcproj` from local clips, reopen and inspect its track layout, preview one frame, export a playable clip, and verify MCP tool discovery. Keep `.film` tests runnable with no FilmCraft install.
