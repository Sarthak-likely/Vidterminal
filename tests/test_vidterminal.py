import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import vidterminal as vt


def project(*scenes, **fields):
    return dict(width=160, height=96, fps=12, scenes=list(scenes), **fields)


class ValidationTests(unittest.TestCase):
    def test_field_errors(self):
        for spec, path in [({}, 'scenes'), (project({}) | {'width': 99}, 'width/height'),
                           (project({'effects': ['made-up']}), r'scenes\[0\].effects\[0\].name'),
                           (project({'effects': [{'name': 'blur', 'params': {'sigma': '1,negate'}}]}), r'params.sigma'),
                           (project({'narration': {'text': 'Hi', 'steps': 6}}), r'narration.steps'),
                           (project({'transition': 'fade'}), r'scenes\[0\].transition'),
                           (project({'duration': .5, 'transition': 'fade'}, {}), r'scenes\[0\].transition'),
                           (project({'bg': {'type': 'video', 'path': '/bad/path'}}), r'bg.path')]:
            with self.subTest(spec=spec), self.assertRaisesRegex(ValueError, path):
                vt.validate(spec)

    def test_check_and_catalog(self):
        cli = [sys.executable, str(vt.HERE / 'vidterminal.py')]
        template = subprocess.check_output([*cli, 'template', '--narrated'], text=True)
        result = subprocess.run([*cli, 'check', '-'], input=template, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), {'ok': True, 'scenes': 2, 'needs_narration': True})
        result = subprocess.run([*cli, 'check', '-'], input='{}', capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('scenes', json.loads(result.stdout)['error'])
        catalog = json.loads(subprocess.check_output([*cli, 'effects'], text=True))
        self.assertIn('grayscale', catalog['video'])
        self.assertIn('wipe-left', catalog['transitions']['types'])


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires FFmpeg and ffprobe')
class RenderTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix='vidterminal-tests-')
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.out = self.work / 'result.mp4'

    def make_media(self, *args):
        vt.ffmpeg(list(args), 'Create test fixture')

    def streams(self):
        info = subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', self.out])
        return {stream['codec_type']: stream for stream in json.loads(info)['streams']}

    def render(self, spec):
        vt.render(spec, self.out, base_dir=self.work, quiet=True)
        return self.streams()

    def test_nearest_neighbor_export_and_padding(self):
        poster = self.work / 'split.png'
        self.make_media('-f', 'lavfi', '-i', 'color=black:s=64x64,drawbox=x=32:y=0:w=32:h=64:c=white:t=fill',
                        '-frames:v', '1', '-update', '1', poster)
        spec = {'width': 64, 'height': 64, 'scenes': [{'duration': .1, 'bg': {'type': 'image', 'path': poster.name}}]}
        video = self.render(spec)['video']
        self.assertEqual((video['width'], video['height']), (1280, 720))
        pixels = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', self.out, '-frames:v', '1',
                                          '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
        row = pixels[360 * 1280:361 * 1280]
        self.assertLess(row[639], 30)
        self.assertGreater(row[640], 220)
        self.assertGreater(row[999], 220)
        self.assertLess(row[1000], 30)
        video = self.render(spec | {'export_size': 'native'})['video']
        self.assertEqual((video['width'], video['height']), (64, 64))
        cli = [sys.executable, str(vt.HERE / 'vidterminal.py')]
        subprocess.run([*cli, 'render', '-', '--export-size', '1080p', '-o', self.out], cwd=self.work,
                       input=json.dumps(spec | {'export_size': 'native'}), text=True, capture_output=True, check=True)
        video = self.streams()['video']
        self.assertEqual((video['width'], video['height']), (1920, 1080))

    def test_mixed_cut_and_overlap(self):
        for transitions in [('cut', 'cut', 'cut'), ('cut', 'fade', 'wipe-left'), ('dissolve', 'cut', 'fade')]:
            with self.subTest(transitions=transitions):
                scenes = [{'duration': 1, 'bg': c, 'transition': {'type': t, 'duration': .25}}
                          for c, t in zip(('#f00', '#0f0', '#00f'), transitions)] + [{'duration': 1}]
                video = self.render(project(*scenes))['video']
                self.assertEqual(int(video['nb_frames']), 48 - 3 * sum(t != 'cut' for t in transitions))

    def test_odd_frame_counts_when_cutting(self):
        spec = project(*[{'duration': d / 12} for d in (1, 5, 2, 7, 3, 1)])
        video = self.render(spec)['video']
        self.assertEqual(int(video['nb_frames']), 19)
        self.assertAlmostEqual(float(video['duration']), 19 / 12, places=5)

    def test_media_music_and_title_escaping(self):
        if not vt.find_font():
            self.skipTest('requires a title font')
        poster = 'poster % : ü.png'
        self.make_media('-f', 'lavfi', '-i', 'color=green:s=70x80', '-frames:v', '1',
                        '-update', '1', self.work / poster)
        self.make_media('-f', 'lavfi', '-i', 'color=red:s=80x72:r=12:d=0.5', *vt.ENCODE, self.work / 'clip.mp4')
        self.make_media('-f', 'lavfi', '-i', 'sine=frequency=440:duration=0.25', self.work / 'music.wav')
        spec = project({'duration': 1, 'title': "50% [title]: It's a test\\\nUnicode: déjà vu",
                        'bg': {'type': 'image', 'path': poster}, 'effects': ['kenburns', 'blur', 'darken']},
                       {'duration': 1, 'bg': {'type': 'video', 'path': 'clip.mp4'}},
                       audio={'music': 'music.wav', 'effects': ['volume', 'lowpass', 'fade-out']})
        streams = self.render(spec)
        self.assertEqual(int(streams['video']['nb_frames']), 24)
        self.assertAlmostEqual(float(streams['audio']['duration']), 2, places=2)

    def test_supertonic_arguments_and_short_audio_padding(self):
        tts = self.work / 'tts.py'
        tts.write_text('''import pathlib, subprocess, sys
args = sys.argv[1:]
assert '--no-play' in args
assert args[args.index('--steps') + 1] == '8'
assert args[args.index('--lang') + 1] == 'fr'
assert pathlib.Path(args[args.index('--input-file') + 1]).read_text(encoding='utf-8') == 'Bonjour !'
subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=600:duration=0.5',
                args[args.index('--output') + 1]], check=True)
''', encoding='utf-8')
        with patch.dict(os.environ, SUPERTONIC_TTS=str(tts), SUPERTONIC_PYTHON=sys.executable):
            streams = self.render(project({'narration': {'text': 'Bonjour !', 'effects': ['volume', 'fade-in']}},
                                          {'duration': 1}, lang='fr'))
        self.assertEqual(int(streams['video']['nb_frames']), 29)
        self.assertAlmostEqual(float(streams['audio']['duration']), 29 / 12, places=2)

    def test_failed_render_does_not_replace_output(self):
        self.out.write_bytes(b'previous result')
        invalid = self.work / 'invalid.mp4'
        invalid.write_bytes(b'not a video')
        with self.assertRaisesRegex(RuntimeError, 'Render scene 1'):
            self.render(project({'bg': {'type': 'video', 'path': 'invalid.mp4'}}))
        self.assertEqual(self.out.read_bytes(), b'previous result')

    def test_missing_supertonic_is_an_error(self):
        with patch.dict(os.environ, SUPERTONIC_TTS=str(self.work / 'missing')):
            with self.assertRaisesRegex(RuntimeError, 'Supertonic not found'):
                self.render(project({'narration': 'Hello'}))
        self.assertFalse(self.out.exists())
