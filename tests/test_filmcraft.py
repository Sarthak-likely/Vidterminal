import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from vidterminal_core import filmcraft_backend as bridge
import vidterminal as vt


class FilmCraftTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='vidterminal-filmcraft-')
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.cli = self.root / 'fake cli'
        self.cli.write_text(f'#!{sys.executable}\n' + '''import json, sys
from pathlib import Path
args = sys.argv[1:]
if args == ['--version']:
    print('filmcraft-cli 0.fixture')
elif 'import' in args:
    save = Path(args[args.index('--save-as') + 1])
    items = list(range(1, len(args) - args.index('import')))
    save.write_text(json.dumps(items), encoding='utf-8')
    print(json.dumps({'items': items}))
elif 'file.newSequence' in args:
    src = Path(args[args.index('--project') + 1])
    save = Path(args[args.index('--save-as') + 1])
    params = json.loads(args[-1])
    assert json.loads(src.read_text(encoding='utf-8')) == params['fromItems']
    save.write_text(json.dumps(params), encoding='utf-8')
    print(json.dumps({'sequence': 7}))
else:
    print(json.dumps({'args': args, 'stdin': sys.stdin.read()}))
    sys.exit(17)
''', encoding='utf-8')
        self.cli.chmod(0o755)
        env = patch.dict(os.environ, FILMCRAFT_CLI=str(self.cli), FILMCRAFT_GUI=str(self.cli))
        env.start()
        self.addCleanup(env.stop)

    def invoke(self, *args, input=None):
        return subprocess.run([sys.executable, vt.HERE / 'vidterminal.py', *args],
                              capture_output=True, text=True, input=input, timeout=10)

    def test_passthrough_and_status(self):
        status = self.invoke('filmcraft-status')
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertEqual(json.loads(status.stdout)['cli']['version'], 'filmcraft-cli 0.fixture')
        for mode in ('filmcraft', 'filmcraft-ui'):
            result = self.invoke(mode, 'mcp', '--headless', '--project', 'a b.fcproj', input='wire\n')
            self.assertEqual(result.returncode, 17)
            self.assertEqual(json.loads(result.stdout), {'args': ['mcp', '--headless', '--project', 'a b.fcproj'], 'stdin': 'wire\n'})

    def test_invalid_override(self):
        with patch.dict(os.environ, FILMCRAFT_CLI=str(self.root / 'missing')):
            result = self.invoke('filmcraft', 'commands')
        self.assertEqual(result.returncode, 1)
        self.assertIn('FILMCRAFT_CLI is set but not executable', result.stderr)

    def test_creates_ordered_project_without_overwriting(self):
        media = [self.root / 'scene one.mp4', self.root / 'scene two.mp4']
        for path in media:
            path.touch()
        out = self.root / 'assembled cut.fcproj'
        created = self.invoke('filmcraft-project', *media, '-o', out)
        self.assertEqual(created.returncode, 0, created.stderr)
        self.assertEqual(json.loads(created.stdout), {'ok': True, 'output': str(out), 'items': [1, 2], 'sequence': 7})
        self.assertEqual(json.loads(out.read_text()), {'name': 'assembled cut', 'fromItems': [1, 2]})
        self.assertFalse(list(self.root.glob('.vidterminal-*')))
        self.assertEqual(self.invoke('filmcraft-project', *media, '-o', out).returncode, 1)
        self.assertEqual(json.loads(out.read_text())['fromItems'], [1, 2])

    def test_python_api_no_shell(self):
        with self.assertRaises(TypeError):
            bridge.run_filmcraft('exec something')
        self.assertEqual(bridge.run_filmcraft(['--version'], capture_output=True, text=True).stdout.strip(),
                         'filmcraft-cli 0.fixture')
