#!/usr/bin/env python3
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

VIDTERMINAL = Path(__file__).resolve().parents[1] / 'vidterminal.py'


def run(args, *, cwd=None, stdin=None, env=None):
    result = subprocess.run(args, cwd=cwd, input=stdin, env=env, capture_output=True, text=True, timeout=240)
    if result.returncode:
        raise RuntimeError(f'{args[0]} exited {result.returncode}: {result.stdout}\n{result.stderr}')
    return result.stdout


def render(root, name, spec, expected_frames, *, audio=False, env=None, output_size=(1280, 720)):
    output = root / f'{name}.mp4'
    start = time.monotonic()
    response = run([sys.executable, VIDTERMINAL, 'render', '-', '--json', '-o', output], cwd=root,
                   stdin=json.dumps(spec), env=env)
    assert json.loads(response) == {'ok': True, 'output': str(output)}, response
    streams = json.loads(run(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', output]))['streams']
    tracks = {stream['codec_type']: stream for stream in streams}
    video = tracks['video']
    assert video['codec_name'] == 'h264', video['codec_name']
    assert (video['width'], video['height']) == output_size, video
    assert int(video['nb_frames']) == expected_frames, (video['nb_frames'], expected_frames)
    seconds = expected_frames / spec['fps']
    assert abs(float(video['duration']) - seconds) < .001, video['duration']
    assert ('audio' in tracks) == audio, tracks.keys()
    if audio:
        assert tracks['audio']['codec_name'] == 'aac', tracks['audio']['codec_name']
        assert abs(float(tracks['audio']['duration']) - seconds) < .025, tracks['audio']['duration']
    timestamps = json.loads(run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_frames',
                                 '-show_entries', 'frame=best_effort_timestamp_time', '-of', 'json', output]))['frames']
    assert len(timestamps) == expected_frames, len(timestamps)
    for i, frame in enumerate(timestamps):
        pts = float(frame['best_effort_timestamp_time'])
        assert abs(pts - i / spec['fps']) < .0001, (name, i, pts)
    run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-xerror', '-threads', '2', '-i', output,
         '-map', '0:v:0', '-map', '0:a:0?', '-f', 'null', '-'])
    return f'{name}: {len(spec["scenes"])} scenes, {expected_frames} frames, {seconds:.2f}s video, {time.monotonic() - start:.2f}s elapsed'


def storyboard(count, fps, width, height, *, mixed=False, short=False):
    scenes = []
    frames = 0
    names = ('cut', 'fade', 'wipe-left', 'slide-up', 'dissolve', 'circleopen')
    for i in range(count):
        length = 1 + (i * 7) % 13 if short else fps + (i * 7) % 13
        name = names[i % len(names)] if mixed and i < count - 1 else 'cut'
        overlap = 0 if name == 'cut' else (2 + i % 3)
        scene = {'duration': length / fps, 'bg': f'#{(0x374151 + 0x025d51 * i) & 0xffffff:06x}'}
        if overlap:
            scene['transition'] = {'type': name, 'duration': overlap / fps}
        if i % 8 == 0:
            scene['effects'] = ['grayscale', {'name': 'fade-out', 'params': {'duration': .1}}]
        scenes.append(scene)
        frames += length - overlap
    return dict(width=width, height=height, fps=fps, scenes=scenes), frames


def main():
    with tempfile.TemporaryDirectory(prefix='vidterminal-stress-') as directory:
        root = Path(directory)
        run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=220:r=44100:d=0.2', root / 'bed.wav'])
        cuts, cut_frames = storyboard(64, 29, 192, 108, short=True)
        mixed, mixed_frames = storyboard(64, 24, 192, 108, mixed=True)
        mixed['audio'] = {'music': 'bed.wav', 'effects': ['highpass', 'compressor', 'fade-out']}
        hd, hd_frames = storyboard(8, 30, 1920, 1080, mixed=True)
        speech, speech_frames = storyboard(16, 24, 192, 108, mixed=True)
        speech['audio'] = {'music': 'bed.wav'}
        for i, scene in enumerate(speech['scenes']):
            scene['narration'] = {'text': f'Scene {i + 1}', 'lang': ('en', 'fr')[i % 2],
                                  'effects': ['volume', 'fade-in'], 'pad_before': .1}
        fixture = root / 'tts_fixture.py'
        fixture.write_text('import shutil, sys\n'
                           'assert sys.argv[sys.argv.index("--steps") + 1] == "8"\n'
                           'assert sys.argv[sys.argv.index("--lang") + 1] in ("en", "fr")\n'
                           'shutil.copyfile("bed.wav", sys.argv[sys.argv.index("--output") + 1])\n',
                           encoding='utf-8')
        env = dict(os.environ, SUPERTONIC_TTS=str(fixture), SUPERTONIC_PYTHON=sys.executable)
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(render, root, '64-cuts', cuts, cut_frames),
                    pool.submit(render, root, '64-mixed-with-music', mixed, mixed_frames, audio=True),
                    pool.submit(render, root, '1080p-mixed', hd, hd_frames, output_size=(1920, 1080)),
                    pool.submit(render, root, '16-narration-fixtures-with-music', speech, speech_frames, audio=True, env=env)]
            for job in concurrent.futures.as_completed(jobs):
                print(job.result(), flush=True)
        limit = cuts | {'scenes': cuts['scenes'] + [{}]}
        rejected = subprocess.run([sys.executable, VIDTERMINAL, 'check', '-'], input=json.dumps(limit),
                                  capture_output=True, text=True, timeout=10)
        assert rejected.returncode == 1 and not json.loads(rejected.stdout)['ok'], rejected.stdout
        print('65-scene check: rejected as expected')


if __name__ == '__main__':
    main()
