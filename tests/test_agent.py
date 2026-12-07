import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import vidterminal as vt

CLI = [sys.executable, str(vt.HERE / 'vidterminal.py')]
VIDEO = shutil.which('ffmpeg') and shutil.which('ffprobe')


class FilmTests(unittest.TestCase):
    def test_quoted_text_colors_and_timing(self):
        script = '''# comment
canvas 960x540
fps 24
lang fr
export 720p
scene "It's the Moon" 1500ms
  gradient #135 #aabbcc
  text 'View "A"' size=20 color=#fff bold=true
  say "Bonjour !" voice=F1 pad_before=50ms
  voice-fx fade-out duration=200ms
  effect blur sigma=2
  transition wipe-left 0.25s
scene "Credits"
'''
        result = vt.compile_film(script)
        first = result['scenes'][0]
        self.assertEqual((result['width'], result['height'], result['fps']), (960, 540, 24))
        self.assertEqual(first['title'], "It's the Moon")
        self.assertEqual(first['duration'], 1.5)
        self.assertEqual(first['bg']['from'], '#135')
        self.assertEqual(first['texts'][0], {'text': 'View "A"', 'size': 20, 'color': '#fff', 'bold': True})
        self.assertEqual(first['narration']['pad_before'], .05)
        self.assertEqual(first['narration']['effects'][0]['params']['duration'], .2)
        self.assertEqual(first['transition'], {'type': 'wipe-left', 'duration': .25})

    def test_error_line_numbers(self):
        cases = [
            ('# hello\nscene "unclosed\n', '2: No closing quotation'),
            ('scene Intro\n  effect blur sigma=31', r'2: scenes\[0\]\.effects\[0\]\.params\.sigma'),
            ('scene Intro\n  text "too big" size=2000', r'2: scenes\[0\]\.texts\[0\]\.size'),
            ('scene Intro\n  bg #001122\n  image pic.png', '3: bg is already set'),
            ('scene Intro\n  transition fade 200ms', r'2: scenes\[0\]\.transition'),
            ('scene Intro\n  music track.wav', '2: music must appear before the first scene'),
        ]
        for text, message in cases:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'broken.film:' + message):
                vt.compile_film(text, source='broken.film')

    def test_cli_template_compile_and_check(self):
        script = subprocess.check_output([*CLI, 'template', '--format', 'film'], text=True)
        result = subprocess.check_output([*CLI, 'compile', '-'], input=script, text=True)
        self.assertEqual(len(json.loads(result)['scenes']), 2)
        result = subprocess.run([*CLI, 'check', '-'], input='scene Intro\n  image "absent.jpg"', text=True,
                                capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('<stdin>:2:', json.loads(result.stdout)['error'])

    @unittest.skipUnless(VIDEO, 'requires FFmpeg and ffprobe')
    def test_render_film_from_other_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            vt.ffmpeg(['-f', 'lavfi', '-i', 'color=green:s=64x64', '-frames:v', '1',
                       '-update', '1', folder / 'Scene image.png'], 'Create a fixture')
            source = folder / 'document.film'
            source.write_text('canvas 64x64\nscene "" 1s\n  image "Scene image.png"\n', encoding='utf-8')
            output = folder / 'report.mp4'
            result = subprocess.check_output([*CLI, 'render', source, '-o', output, '--json'], text=True)
            self.assertEqual(json.loads(result), {'ok': True, 'output': str(output)})
            self.assertTrue(output.is_file())


class MCPTests(unittest.TestCase):
    def request(self, *messages):
        wire = [{'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}},
                {'jsonrpc': '2.0', 'method': 'notifications/initialized'}, *[
                    {'jsonrpc': '2.0', 'id': i, **msg} for i, msg in enumerate(messages, 2)]]
        result = subprocess.run([*CLI, 'mcp'], input=''.join(json.dumps(msg) + '\n' for msg in wire),
                                text=True, capture_output=True, check=True, timeout=20)
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([r['id'] for r in replies], list(range(1, len(messages) + 2)))
        self.assertEqual(replies[0]['result']['protocolVersion'], '2025-06-18')
        return replies[1:]

    @staticmethod
    def tool(name, **kwargs):
        return {'method': 'tools/call', 'params': {'name': 'vidterminal_' + name, 'arguments': kwargs}}

    @staticmethod
    def payload(reply):
        return json.loads(reply['result']['content'][0]['text'])

    def test_tools_and_errors(self):
        listed, guide, bad, good = self.request({'method': 'tools/list'}, self.tool('guide'),
                                                self.tool('check', script='not-a-command'),
                                                self.tool('check', script='scene Intro 2s'))
        self.assertEqual(len(listed['result']['tools']), 4)
        self.assertIn('scene', self.payload(guide)['syntax'])
        self.assertTrue(bad['result']['isError'])
        self.assertIn('unknown command', self.payload(bad)['error'])
        self.assertEqual(self.payload(good), {'ok': True, 'scenes': 1, 'needs_narration': False})

    def test_inspect_frame_ranges(self):
        script = ('fps 25\nscene Intro 1s\n  transition fade 200ms\n'
                  'scene Speech\n  say "Read this out loud."\nscene End 800ms')
        reply, = self.request(self.tool('inspect', script=script))
        timeline = self.payload(reply)
        self.assertEqual(timeline['scenes'][0]['end_frame'], 25)
        self.assertEqual(timeline['scenes'][1]['start_frame'], 20)
        self.assertIsNone(timeline['scenes'][1]['duration_frames'])
        self.assertIsNone(timeline['scenes'][2]['start_frame'])
        self.assertEqual(timeline['scenes'][2]['duration_frames'], 20)
        self.assertIsNone(timeline['duration_frames'])
        plain = vt.inspect_film('fps 25\nscene Intro 1s\n  transition fade 200ms\nscene End 800ms')
        self.assertEqual((plain['duration_frames'], plain['duration_seconds']), (40, 1.6))

    @unittest.skipUnless(VIDEO, 'requires FFmpeg and ffprobe')
    def test_render_over_mcp(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = 'canvas 64x64\nscene "" 200ms\n  bg #183165\n  caption 0s 150ms "Hello"'
            response, = self.request(self.tool('render', script=script, output='agent.mp4', srt='agent.srt', base_dir=tmp))
            result = self.payload(response)
            self.assertEqual(result, {'ok': True, 'output': str(Path(tmp) / 'agent.mp4'), 'srt': str(Path(tmp) / 'agent.srt')})
            self.assertTrue(Path(result['output']).is_file())
            self.assertIn('Hello', Path(result['srt']).read_text(encoding='utf-8'))
