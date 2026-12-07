# Supertonic narration

`supertonic_tts.py` is the wrapper Vidterminal calls for `say`/`narration` lines.
It synthesizes speech with the [`supertonic`](https://pypi.org/project/supertonic/)
package and is normally run without audio playback, with the language code and
exactly 8 denoising steps requested by the renderer.

Vidterminal resolves the wrapper in this order:

1. `$SUPERTONIC_TTS`
2. `supertonic/supertonic_tts.py` (this folder)
3. `~/supertonic/supertonic_tts.py`
4. `supertonic_tts.py` / `supertonic_tts` on `PATH`

The interpreter is `$SUPERTONIC_PYTHON` when set, otherwise the pipx venv at
`~/.local/share/pipx/venvs/supertonic/bin/python`, otherwise the current Python.

Install the model package with:

```sh
pipx install supertonic        # or: pip install supertonic
```

The wrapper can also be used by hand:

```sh
python3 supertonic_tts.py --text "Hello world" --voice F2 --output hi.wav --no-play
python3 supertonic_tts.py --list-voices
```
