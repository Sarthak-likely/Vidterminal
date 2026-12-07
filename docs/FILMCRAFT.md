# FilmCraft integration

Vidterminal has two editing paths. `.film` is the standalone declarative editor with FFmpeg exports and Supertonic narration. For native FilmCraft projects or exact upstream effects, use the optional **FilmCraft engine**. Vidterminal also has [standalone implementations of selected effects](EFFECTS.md) for `.film` projects. This gives you the features that the installed FilmCraft version exposes through its CLI, MCP server, or desktop UI. An `.fcproj` is a native editable project, not a renamed `.film` script.

## Connect the engine

Install an [official FilmCraft release](https://github.com/storytold/filmcraft/releases), or build from the checkout in `~/filmcraft` following its requirements. Vidterminal looks for `filmcraft-cli` and `filmcraft` in `engines/filmcraft/` (`usr/bin/`, `bin/`, or its root), in `~/filmcraft/target/{release,debug}/`, and on `PATH`. Set `FILMCRAFT_CLI` or `FILMCRAFT_GUI` to override either executable. Nothing is fetched when a command runs. The `.film` renderer still works without FilmCraft. For a portable Linux install, download the matching release tarball, verify it against the upstream digest or signature, and extract it with `tar --strip-components=1 -xf ARCHIVE -C engines/filmcraft` into an empty directory you have created. Keep the `bin/` and `share/` files together.

```sh
vidterminal filmcraft-status
vidterminal filmcraft --version
vidterminal filmcraft commands --json
vidterminal filmcraft describe timeline.place
vidterminal filmcraft export --list-presets
```

`vidterminal filmcraft …` forwards its arguments and exit status unchanged. That includes `exec`, JSONL `run`, `inspect`, project import/export, preview, and all engine commands installed with that version. The Python entry point is `from vidterminal_core.filmcraft_backend import run_filmcraft`; pass an argument list and ordinary `subprocess.run` options.

## Edit a native project

```sh
vidterminal filmcraft-project opening.mp4 interview.mp4 b-roll.mp4 -o outputs/edit.fcproj
vidterminal filmcraft --project outputs/edit.fcproj inspect
vidterminal filmcraft --project outputs/edit.fcproj render --seconds 2 --out outputs/frame.png
vidterminal filmcraft --project outputs/edit.fcproj export outputs/final.mp4
vidterminal filmcraft-ui outputs/edit.fcproj
```

`filmcraft-project` creates a new native sequence with the source clips in order. It links the original files, does not copy them, and refuses to overwrite the project path. For an existing FilmCraft project, use the engine directly; pass `--save` to persist command edits, or `--save-as` to preserve the original. A `.film` render can be imported as **one flattened clip**; the bridge does not translate its layers, effects, or captions into editable FilmCraft objects.

## Coding agents

Register the FilmCraft backend separately from Vidterminal's `.film` MCP server, if your client supports both:

```json
{"mcpServers":{"vidterminal":{"command":"vidterminal","args":["mcp"]},"filmcraft":{"command":"vidterminal","args":["filmcraft","mcp","--demo"]}}}
```

Use an absolute launcher path if the client cannot find the shell's `PATH`. Replace `--demo` with `--project /absolute/path/edit.fcproj` for an existing project. Discover commands using `command_list`, inspect project/sequence IDs before editing, and use `command_run` or `command_batch`; preview the result before exporting. Use the upstream [FilmCraft agent guide](https://github.com/storytold/filmcraft/blob/main/docs/agents.md) for detailed tool parameters and which operations require the desktop. Enable the backend only for trusted local agents; FilmCraft commands have your user's file access.

## Coverage

Run `make filmcraft-test` with a working engine to exercise native project creation, reopening, PNG preview, MP4 export, and MCP discovery. See [PARITY.md](PARITY.md) for the distinction between standalone features, engine-backed features, and missing interchange. FilmCraft is a separate upstream project; its release includes its own licenses and optional system dependencies.
