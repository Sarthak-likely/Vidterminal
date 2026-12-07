import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from vidterminal_core import editor_effects as fx
import vidterminal as vt


class CatalogTests(unittest.TestCase):
    def test_typed_catalog_and_validation(self):
        catalog = vt.catalog_json()
        self.assertTrue(catalog['video']['lut']['file']['required'])
        self.assertIn('vintage', catalog['video']['rgb-curves']['preset']['choices'])
        self.assertIn('ultra-key', catalog['overlay'])
        self.assertEqual(catalog['aliases']['video']['mosaic'], 'pixelate')
        for text, error in (
            ('effect lut', 'required parameter'),
            ('effect rgb-curves preset=bogus', 'expected one of'),
            ('effect rgb-curves preset="vintage,negate"', 'expected one of'),
            ('effect rgb-curves master="0/0 0/0.5 1/1"', 'strictly increasing x'),
            ('effect "Color Pass" color="green:blend=1"', 'expected a hex color'),
            ('effect ultra-key', 'keying requires an overlay'),
            ('effect find-edges high=0.1 low=0.9', 'must be greater'),
        ):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, '<film>:2: .*' + error):
                vt.compile_film('scene Intro\n  ' + text)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires FFmpeg and ffprobe')
class RenderEffectsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='vidterminal-effects-')
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.out = self.work / 'effect.mp4'
        self.lut = self.work / 'swap red & blue.cube'
        self.lut.write_text('LUT_3D_SIZE 2\n' + ''.join(f'{b} {g} {r}\n'
                            for b in (0, 1) for g in (0, 1) for r in (0, 1)), encoding='ascii')

    def render(self, film):
        vt.render_film('canvas 128x72\nexport native\nfps 24\n' + film, self.out, base_dir=self.work, quiet=True)

    def pixels(self):
        return subprocess.check_output(['ffmpeg', '-v', 'error', '-i', self.out, '-frames:v', '1',
                                        '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])

    def tracks(self):
        data = subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', self.out])
        return {track['codec_type']: track for track in json.loads(data)['streams']}

    def test_new_picture_effects_render(self):
        options = {'lut': 'file="swap red & blue.cube"', 'rgb-curves': 'master="0/0 0.5/0.65 1/1"', 'tint': 'white=#ffd090'}
        scenes = ''.join(f'scene "" 500ms\n  gradient #0a7b70 #ed986a\n  effect {name} {options.get(name, "")}\n'
                         for name in fx.FILMCRAFT_VIDEO)
        self.render(scenes)
        self.assertEqual(int(self.tracks()['video']['nb_frames']), 12 * len(fx.FILMCRAFT_VIDEO))
        self.assertAlmostEqual(float(self.tracks()['video']['duration']), .5 * len(fx.FILMCRAFT_VIDEO), places=4)

    def test_new_audio_effects_render(self):
        vt.ffmpeg(['-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=0.6', self.work / 'tone.wav'], 'Create tone')
        scenes = ''.join(f'scene "" 600ms\n  sound tone.wav\n  sound-fx {name}\n' for name in fx.FILMCRAFT_AUDIO)
        self.render(scenes)
        tracks = self.tracks()
        self.assertEqual(tracks['audio']['codec_name'], 'aac')
        self.assertAlmostEqual(float(tracks['audio']['duration']), float(tracks['video']['duration']), places=2)

    def test_lut_changes_actual_color(self):
        self.render('scene "" 300ms\n  bg #ff0000\n  effect lut file="swap red & blue.cube" interp=nearest\n')
        r, g, b = self.pixels()[:3]
        self.assertLess(r, 30)
        self.assertGreater(b, 200)

    def test_posterize_time_holds_frames_at_original_output_rate(self):
        vt.ffmpeg(['-f', 'lavfi', '-i', 'testsrc2=size=128x72:rate=24:duration=1',
                   *vt.ENCODE, self.work / 'motion.mp4'], 'Create moving footage')
        self.render('scene "" 1s\n  video motion.mp4\n  effect "Posterize Time" fps=4\n')
        raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', self.out,
                                      '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
        size = 128 * 72
        self.assertEqual(len(raw), 24 * size)
        f0, f1, f6 = raw[:size], raw[size:2*size], raw[6*size:7*size]
        distance = lambda a, b: sum(abs(x-y) for x, y in zip(a, b))
        self.assertLess(distance(f0, f1), distance(f0, f6) / 10)

    def test_luma_key_reveals_dark_areas(self):
        vt.ffmpeg(['-f', 'lavfi', '-i', 'color=black:size=128x72,drawbox=x=32:y=18:w=64:h=36:c=white:t=fill',
                   '-frames:v', '1', '-update', '1', self.work / 'matte.png'], 'Create luma key plate')
        self.render('scene "" 400ms\n  bg #0000ff\n  overlay matte.png x=0 y=0 width=1\n'
                    '  overlay-fx luma-key threshold=0.12 tolerance=0.08 softness=0\n')
        pixels = self.pixels()
        self.assertLess(pixels[0], 30)
        self.assertGreater(pixels[2], 180)
        self.assertGreater(pixels[(36 * 128 + 64) * 3], 190)

    def test_color_key_reveals_picture_behind_overlay(self):
        vt.ffmpeg(['-f', 'lavfi', '-i', 'color=lime:size=96x54,drawbox=x=24:y=12:w=48:h=30:c=red:t=fill',
                   '-frames:v', '1', '-update', '1', self.work / 'key plate.png'], 'Create key plate')
        for name in ('Ultra Key', 'Color Key'):
            with self.subTest(name=name):
                self.render('scene "" 400ms\n  bg #0000ff\n  overlay "key plate.png" x=0 y=0 width=1\n'
                            f'  overlay-fx "{name}" color=#00ff00 similarity=0.15 blend=0\n')
                pixels = self.pixels()
                r, g, b = pixels[:3]
                self.assertGreater(b, 180)
                self.assertLess(g, 50)
                middle = (36 * 128 + 64) * 3
                self.assertGreater(pixels[middle], 175)
                self.assertLess(pixels[middle+2], 75)
