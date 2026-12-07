import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import vidterminal as vt
from vidterminal_core.subtitle_tracks import make_srt, read_srt, speech_cues


class CaptionUnitTests(unittest.TestCase):
    def test_overlapping_cues_are_flattened_and_clamped(self):
        result = make_srt([(0, 1.5, 'First & <literal>'), (1, 2.5, 'Second')], 2)
        self.assertIn('00:00:00,000 --> 00:00:01,000\nFirst &amp; &lt;literal&gt;', result)
        self.assertIn('00:00:01,000 --> 00:00:01,500\nFirst &amp; &lt;literal&gt;\nSecond', result)
        self.assertIn('00:00:01,500 --> 00:00:02,000\nSecond', result)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'captions.srt'
            path.write_text(result, encoding='utf-8')
            self.assertEqual(read_srt(path)[1][2], 'First & <literal>\nSecond')

    def test_auto_timing_and_bad_scene_window(self):
        cues = speech_cues('Welcome to the studio today. Thanks for joining us today.', .35, 3)
        self.assertGreater(len(cues), 1)
        self.assertAlmostEqual(cues[0][0], .35)
        self.assertAlmostEqual(cues[-1][1], 3.35)
        with self.assertRaisesRegex(ValueError, r'bad.film:2: .*caption starts after'):
            vt.compile_film('scene Intro 1s\n  caption 1s 2s "Too late"', source='bad.film')


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires FFmpeg and ffprobe')
class EditingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='vidterminal-editing-')
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.out = self.root / 'movie.mp4'
        self.srt = self.root / 'export.srt'

    def run_film(self, content, **options):
        vt.render_film(content, self.out, base_dir=self.root, quiet=True, **options)
        return json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_chapters',
                                                   '-of', 'json', self.out]))

    def pixels(self, stamp, fmt):
        return subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', str(stamp), '-i', self.out,
                                        '-map', '0:v', '-frames:v', '1', '-pix_fmt', fmt, '-f', 'rawvideo', '-'])

    def test_soft_burn_sidecar_and_chapters(self):
        filters = vt.run(['ffmpeg', '-hide_banner', '-filters'], 'List filters')
        if not any(' subtitles ' in line for line in filters.splitlines()) or not vt.find_font():
            self.skipTest('requires libass subtitles filter and fonts')
        result = self.run_film('''canvas 320x180
captions both lang=eng
scene "" 1s
  bg #000
  chapter "Intro #1; A=B"
  caption 200ms 1s "Caption from the first shot"
  transition fade 250ms
scene "" 1s
  bg #000
  chapter "Credits"
  caption 0s 500ms "Caption from the next shot"
''', srt=self.srt)
        tracks = {s['codec_type']: s for s in result['streams']}
        self.assertEqual(tracks['subtitle']['codec_name'], 'mov_text')
        self.assertEqual(tracks['subtitle']['tags']['language'], 'eng')
        self.assertEqual(result['chapters'][0]['tags']['title'], 'Intro #1; A=B')
        self.assertAlmostEqual(float(result['chapters'][1]['start_time']), 22 / 30, places=3)
        self.assertIn('Caption from the first shot\nCaption from the next shot', self.srt.read_text(encoding='utf-8'))
        self.assertLess(max(self.pixels(.05, 'gray')), 30)
        self.assertGreater(max(self.pixels(.5, 'gray')), 180)

    def test_import_and_auto_from_narration(self):
        fixture = self.root / 'fixture.wav'
        vt.ffmpeg(['-f', 'lavfi', '-i', 'sine=frequency=660:duration=1.5', fixture], 'Create audio fixture')
        (self.root / 'import.srt').write_text('1\n00:00:00,000 --> 00:00:00,150\nImported text\n', encoding='utf-8')
        with patch.object(vt, 'supertonic_command', return_value=['fixture']), \
                patch.object(vt, 'synthesize', return_value=(fixture, 1.5)):
            result = self.run_film('''captions auto
subtitle import.srt
scene
  say "Bonjour et bienvenue." lang=fr pad_before=200ms
''', srt=self.srt)
        exported = self.srt.read_text(encoding='utf-8')
        self.assertIn('00:00:00,000 --> 00:00:00,150\nImported text', exported)
        self.assertIn('00:00:00,200 --> 00:00:01,700\nBonjour et bienvenue.', exported)
        self.assertEqual({s['codec_type'] for s in result['streams']}, {'video', 'audio', 'subtitle'})

    def test_trim_retime_and_layer_compositing(self):
        source = self.root / 'source.mp4'
        overlay = self.root / 'layer.png'
        pip = self.root / 'pip.mp4'
        vt.ffmpeg(['-f', 'lavfi', '-i', 'color=blue:s=160x96:r=20:d=2', '-f', 'lavfi', '-i',
                   'sine=frequency=330:duration=2', *vt.ENCODE, '-c:a', 'aac', source], 'Create clip fixture')
        vt.ffmpeg(['-f', 'lavfi', '-i', 'color=red:s=32x32', '-frames:v', '1', '-update', '1', overlay], 'Create overlay fixture')
        vt.ffmpeg(['-f', 'lavfi', '-i', 'color=lime:s=32x32:r=20:d=0.3', *vt.ENCODE, pip], 'Create PIP fixture')
        result = self.run_film('''canvas 160x96
export native
fps 20
scene
  video source.mp4 in=500ms out=2s speed=1.5 audio=true volume=0.25
  overlay layer.png x=0.1 x_to=0.6 y=0.15 width=0.25 start=200ms end=800ms
  overlay-video pip.mp4 x=0.75 y=0.55 width=0.2 start=200ms
  sound source.mp4 at=150ms in=250ms out=500ms volume=0.15
  sound-fx highpass freq=220
  effect exposure stops=0.3
''')
        tracks = {s['codec_type']: s for s in result['streams']}
        self.assertEqual(int(tracks['video']['nb_frames']), 20)
        self.assertAlmostEqual(float(tracks['audio']['duration']), 1, places=2)
        before = self.pixels(.05, 'rgb24')
        during = self.pixels(.4, 'rgb24')
        after = self.pixels(.9, 'rgb24')
        sample = (25 * 160 + 65) * 3
        self.assertGreater(before[sample + 2], 120)
        self.assertGreater(during[sample], 120)
        self.assertGreater(after[sample + 2], 120)
        pip_sample = (60 * 160 + 125) * 3
        self.assertGreater(during[pip_sample + 1], 120)
        self.assertGreater(after[pip_sample + 2], 120)
