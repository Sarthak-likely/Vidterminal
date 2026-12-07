"""Prepare and verify the persistent 64-scene .film stress project."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / 'examples'
STORYBOARD = EXAMPLES / 'stress-test.film'
MEDIA = EXAMPLES / 'stress-media'
OUT = ROOT / 'outputs'
CLI = [sys.executable, ROOT / 'vidterminal.py']
FPS = 30
SCENES = 64
SPEECH = {5: ('en', 'The pipeline is under load.'), 26: ('fr', 'Les effets fonctionnent.'),
          45: ('es', 'La mezcla sigue en marcha.')}
TRANSITIONS = (None, 'fade', 'wipe-left', 'slide-up', 'circleopen', None, 'fade-black',
               'dissolve', 'horizontal-blur', 'zoom-in', 'radial', 'pixelize')
EFFECTS = (
    ('rgb-curves master="0/0 0.25/0.18 0.7/0.8 1/1"', 'grade saturation=1.2', 'vignette'),
    ('gaussian-blur sigma=2', 'directional-blur angle=35 radius=5', 'unsharp-mask amount=1.1'),
    ('tint black=#1a2341 white=#ffe7b1 amount=0.9', 'noise amount=12 seed=42', 'grid spacing=64 opacity=0.25'),
    ('lut file="stress-media/Stress Look.cube"', 'color-balance hi_r=0.12 shadow_b=0.15', 'vibrance intensity=0.45'),
    ('posterize-time fps=6', 'posterize levels=7', 'echo frames=3'),
    ('crop left=0.1 right=0.05 top=0.05 bottom=0.05', 'lens-distortion amount=0.15', 'offset x=0.045'),
    ('color-pass color=#30c773 similarity=0.21 blend=0.1', 'channel-mix red=1.2 green=0.85', 'gamma-correction'),
    ('fast-box-blur radius=3 passes=1', 'camera-blur radius=1.5', 'median radius=2'),
    ('find-edges low=0.07 high=0.2', 'emboss', 'brightness-contrast contrast=1.4'),
    ('mosaic size=7', 'sharpen strength=0.9', 'rgb-split red=3 blue=-3'),
    ('proc-amp contrast=1.2 hue=24', 'levels black=0.025 white=0.96', 'rotate degrees=-2'),
    ('exposure stops=0.3', 'temperature kelvin=4200', 'sepia'),
)
SOUND = (
    ('de-esser intensity=0.35', 'noise-gate threshold=0.035', 'hard-limiter limit=0.85'),
    ('bandpass freq=1200 q=1.2', 'de-hummer freq=60', 'vocal-enhancer amount=0.8'),
    ('multitap-delay delay_ms=55 decay=0.32', 'phaser speed=0.7', 'balance position=-0.25'),
    ('channel-volume left=0.6 right=1', 'swap-channels', 'single-band-compressor ratio=3'),
    ('automatic-click-remover', 'declip', 'distortion bits=12 mix=0.18'),
    ('fill-left-with-right', 'fill-right-with-left', 'invert', 'mute'),
)


def call(args, *, env=None):
    result = subprocess.run(args, cwd=ROOT, env=env, text=True, capture_output=True, timeout=360)
    if result.returncode:
        raise RuntimeError(f'{args[0]} exited {result.returncode}:\n{result.stdout}\n{result.stderr}')
    return result.stdout


def timing():
    spans = []
    cursor = 0
    for i in range(SCENES):
        length = 90 if i in SPEECH else 37 + (i * 7 % 20)
        transition = TRANSITIONS[i % len(TRANSITIONS)] if i != SCENES - 1 else None
        overlap = 5 + i % 6 if transition else 0
        spans.append((cursor, length, transition, overlap))
        cursor += length - overlap
    return spans, cursor


def seconds(frames):
    return f'{frames / FPS:.6f}s'


def project_text():
    lines = ['# 64-scene renderer stress test. Fixtures: python3 tests/stress_film.py --prepare-only',
             '# Explicit scene durations make the reference frame count independent of TTS speed.',
             'canvas 640x360', 'export 720p', f'fps {FPS}', 'captions both auto=true size=20',
             'subtitle "stress-media/Imported captions.srt"',
             'music "stress-media/Looping bed.wav" volume=0.08', 'music-fx lowpass freq=1800',
             'music-fx gain db=-2', 'music-fx fade-out duration=650ms', '']
    for i, (_, length, transition, overlap) in enumerate(timing()[0]):
        number = i + 1
        name = EFFECTS[i % len(EFFECTS)][0].split()[0].replace('-', ' ').title()
        lines.append(f'scene "{number:02d} / {name}" {seconds(length)}')
        if i % 8 == 0:
            lines.append(f'  chapter "Pass {i // 8 + 1:02d}"')
        color_a = (0x152d46 + i * 0x02010b) & 0xffffff
        color_b = (0x846744 + i * 0x030d06) & 0xffffff
        if i % 3 != 0:
            lines.append(f'  video "stress-media/Moving source.mp4" in={200 + 70*(i % 7)}ms out=3900ms speed={0.8 + .2*(i % 5):.1f}' +
                         (' audio=true volume=0.14' if i % 4 == 1 else ''))
        else:
            lines.append(f'  gradient #{color_a:06x} #{color_b:06x}')
        lines.extend(f'  effect {fx}' for fx in EFFECTS[i % len(EFFECTS)])
        if i % 2 == 0:
            plate = 'overlay-video "stress-media/Green screen.mov"' if i % 4 == 0 else 'overlay assets/key-plate.ppm'
            lines.extend((f'  {plate} width=0.22 x=0.07 x_to=0.70 y=0.30 start=150ms end={seconds(length - 5)} opacity=0.9',
                          '  overlay-fx "Ultra Key" color=#00ff00 similarity=0.18 blend=0.04',
                          '  overlay-fx unsharp-mask amount=0.7'))
        if i % 5 == 0:
            lines.extend(('  overlay "stress-media/Matte plate.png" width=0.16 x=0.78 y=0.14 start=100ms',
                          '  overlay-fx luma-key threshold=0.10 tolerance=0.10 softness=0.02'))
        if i % 2 == 1:
            lines.append('  sound "stress-media/Looping bed.wav" at=130ms in=80ms out=800ms volume=0.2')
            lines.extend(f'  sound-fx {fx}' for fx in SOUND[(i // 2) % len(SOUND)])
        lines.append(f'  text "PIPELINE STRESS / {number:02d}" size=16 x=0.04 y=0.08 box=#101525 start=100ms end={seconds(length - 3)}')
        if i in SPEECH:
            lang, text = SPEECH[i]
            lines.extend((f'  say "{text}" lang={lang} pad_before=200ms', '  voice-fx de-esser intensity=0.3'))
        else:
            lines.append(f'  caption 200ms {seconds(length - 1)} "Scene {number:02d}: {name}"')
        if transition:
            lines.append(f'  transition {transition} {seconds(overlap)}')
        lines.append('')
    return '\n'.join(lines)


def prepare():
    MEDIA.mkdir(parents=True, exist_ok=True)
    ff = ['ffmpeg', '-v', 'error', '-y', '-nostdin', '-filter_threads', '1', '-filter_complex_threads', '1']
    call([*ff, '-f', 'lavfi', '-i', 'testsrc2=size=640x360:rate=30:duration=4', '-f', 'lavfi', '-i',
          'sine=frequency=330:sample_rate=48000:duration=4', '-c:v', 'libx264', '-threads', '2', '-c:a', 'aac',
          MEDIA / 'Moving source.mp4'])
    call([*ff, '-f', 'lavfi', '-i',
          'color=lime:s=192x108:r=30:d=2,drawbox=x=64:y=24:w=64:h=60:c=red:t=fill,drawbox=x=86:y=38:w=20:h=32:c=white:t=fill',
          '-c:v', 'libx264', '-threads', '2', MEDIA / 'Green screen.mov'])
    call([*ff, '-f', 'lavfi', '-i', 'color=black:s=96x54,drawbox=x=20:y=12:w=56:h=30:c=white:t=fill',
          '-frames:v', '1', '-update', '1', MEDIA / 'Matte plate.png'])
    call([*ff, '-f', 'lavfi', '-i', 'sine=frequency=220:sample_rate=44100:duration=0.8', MEDIA / 'Looping bed.wav'])
    (MEDIA / 'Stress Look.cube').write_text('LUT_3D_SIZE 2\n' + ''.join(
        f'{0.86*r + 0.08*g:.5f} {0.92*g + 0.04*b:.5f} {0.16*r + 0.82*b:.5f}\n'
        for b in (0, 1) for g in (0, 1) for r in (0, 1)), encoding='ascii')
    (MEDIA / 'Imported captions.srt').write_text('1\n00:00:00,100 --> 00:00:00,850\nImported SRT + scene captions\n', encoding='utf-8')


def verify(video, srt, spans, expected):
    probe = json.loads(call(['ffprobe', '-v', 'error', '-show_streams', '-show_chapters', '-of', 'json', video]))
    tracks = {item['codec_type']: item for item in probe['streams']}
    picture, sound, subs = (tracks[kind] for kind in ('video', 'audio', 'subtitle'))
    assert (picture['codec_name'], picture['width'], picture['height']) == ('h264', 1280, 720), picture
    assert (sound['codec_name'], subs['codec_name']) == ('aac', 'mov_text')
    assert int(picture['nb_frames']) == expected, picture
    assert abs(float(picture['duration']) - expected / FPS) < .001, picture
    assert abs(float(sound['duration']) - expected / FPS) < .025, sound
    assert len(probe['chapters']) == 8, probe['chapters']
    for chapter, (frame, _, _, _) in zip(probe['chapters'], spans[::8]):
        assert abs(float(chapter['start_time']) - frame / FPS) < .001, chapter
    pts = json.loads(call(['ffprobe', '-v', 'error', '-threads', '2', '-select_streams', 'v:0', '-show_frames',
                           '-show_entries', 'frame=best_effort_timestamp_time', '-of', 'json', video]))['frames']
    assert len(pts) == expected, len(pts)
    for i, frame in enumerate(pts):
        assert abs(float(frame['best_effort_timestamp_time']) - i / FPS) < .0001, (i, frame)
    call(['ffmpeg', '-v', 'error', '-xerror', '-threads', '2', '-i', video, '-map', '0:v:0', '-map', '0:a:0', '-f', 'null', '-'])
    soft = call(['ffmpeg', '-v', 'error', '-i', video, '-map', '0:s:0', '-f', 'srt', '-'])
    sidecar = srt.read_text(encoding='utf-8')
    for line in ('Imported SRT + scene captions', 'Scene 64:', *(entry[1] for entry in SPEECH.values())):
        assert line in sidecar and line in soft, line
    return len(probe['chapters'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-only', action='store_true', help='create the deterministic local media, skip render')
    parser.add_argument('--write-film', action='store_true', help='regenerate examples/stress-test.film')
    parser.add_argument('--real-speech', action='store_true', help='use the installed Supertonic model instead of a WAV fixture')
    args = parser.parse_args()
    if args.write_film or not STORYBOARD.is_file():
        STORYBOARD.parent.mkdir(parents=True, exist_ok=True)
        STORYBOARD.write_text(project_text(), encoding='utf-8')
    prepare()
    if args.prepare_only:
        print(f'Media ready: {MEDIA}')
        return
    spans, expected = timing()
    assert STORYBOARD.read_text(encoding='utf-8') == project_text(), 'fixture storyboard changed; use --write-film to regenerate'
    OUT.mkdir(exist_ok=True)
    name = 'stress-test' if args.real_speech else 'stress-test-fixture'
    video, srt = OUT / f'{name}.mp4', OUT / f'{name}.srt'
    env = dict(os.environ, FILMCRAFT_CLI='/nonexistent', FILMCRAFT_GUI='/nonexistent')
    if not args.real_speech:
        wrapper = MEDIA / 'tts-fixture.py'
        wrapper.write_text('import pathlib, shutil, sys\n'
                           'args = sys.argv[1:]\n'
                           'assert args[args.index("--steps") + 1] == "8"\n'
                           'assert args[args.index("--lang") + 1] in {"en", "fr", "es"}\n'
                           'shutil.copyfile(pathlib.Path(__file__).with_name("Looping bed.wav"), args[args.index("--output") + 1])\n',
                           encoding='utf-8')
        env.update(SUPERTONIC_TTS=str(wrapper), SUPERTONIC_PYTHON=sys.executable)
    start = time.monotonic()
    checked = json.loads(call([*CLI, 'check', STORYBOARD], env=env))
    assert checked == {'ok': True, 'scenes': SCENES, 'needs_narration': True}, checked
    print(f'Rendering {SCENES} scenes (using {"Supertonic" if args.real_speech else "a speech fixture"})…', flush=True)
    rendered = json.loads(call([*CLI, 'render', STORYBOARD, '-o', video, '--srt', srt, '--json'], env=env))
    assert rendered == {'ok': True, 'output': str(video), 'srt': str(srt)}, rendered
    chapters = verify(video, srt, spans, expected)
    print(f'{SCENES} scenes, {expected} frames, {expected / FPS:.3f}s, {chapters} chapters, '
          f'{time.monotonic() - start:.1f}s elapsed')
    print(f'{video}\n{srt}')


if __name__ == '__main__':
    main()
