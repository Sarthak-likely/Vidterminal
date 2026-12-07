# Vidterminal agent workflow

Read [DSL.md](docs/DSL.md) and [LLM.md](docs/LLM.md). For a video request, write a `.film` storyboard, run `vidterminal check storyboard.film`, then `vidterminal render storyboard.film -o outputs/movie.mp4 --json`. If `vidterminal` is not on PATH, run `python3 vidterminal.py` from the project directory with the same arguments. Use requested local assets, narration, and captions as appropriate. Return the actual MP4 path after successful rendering. Keep the storyboard for revisions.

Run `make test` after changes and `make stress` for renderer or timing changes. The local `ncursespp.h` powers the optional TUI; the CLI and MCP do not require it.
