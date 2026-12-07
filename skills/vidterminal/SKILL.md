---
name: vidterminal
description: Create or edit a local MP4 from a user's video brief, supplied media, titles, and multilingual narration using the Vidterminal .film DSL. Use when the user asks for a finished video, a storyboard, a title card, or a narrated video.
---

Use `vidterminal guide` for the DSL and `vidterminal effects` for the effect catalog. The CLI must be on PATH. If MCP tools are available instead, use `vidterminal_guide`, `vidterminal_check`, and `vidterminal_render`.

1. Write a `.film` storyboard in the working directory. Use the user's local assets, or make a video with generated solid/gradient backgrounds, titles, and `say` narration. Do not invent asset filenames or claim a text-to-video model generated footage. Use `lang` for the narration language.
2. Run `vidterminal check story.film`. Fix any reported errors.
3. Run `vidterminal render story.film -o video.mp4 --json`. Return the actual MP4 path on success. Keep the `.film` script so the video can be edited or reproduced. Do not stop at the script unless that is what the user asked for.

For MCP, provide the full script and an absolute output path or an explicit `base_dir`. To avoid replacing a user's existing video, choose a new output path unless the user asked to overwrite it.
