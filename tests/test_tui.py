import errno
import fcntl
from pathlib import Path
import os
import re
import select
import shutil
import struct
import subprocess
import tempfile
import termios
import time
import unittest

LAUNCHER = Path(__file__).resolve().parents[1] / 'vidterminal-tui'


@unittest.skipUnless(LAUNCHER.is_file(), 'build the TUI with make from the project root')
class TerminalTests(unittest.TestCase):
    def start(self, work, **environment):
        self.master, slave = os.openpty()
        self.addCleanup(os.close, self.master)
        try:
            self.original_mode = termios.tcgetattr(slave)
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
            self.process = subprocess.Popen([LAUNCHER], cwd=work, stdin=slave, stdout=slave, stderr=slave,
                                            env=dict(os.environ, TERM='xterm-256color', **environment))
        finally:
            os.close(slave)
        self.addCleanup(self.stop)
        self.transcript = b''
        self.read_until(b'Vidterminal / ncurses++', screen_text=True)

    def stop(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait(timeout=5)

    def read_until(self, marker, *, screen_text=False):
        def contents():
            if screen_text:
                return re.sub(rb'\x1b\[[0-?]*[ -/]*[@-~]', b'', self.transcript)
            return self.transcript

        deadline = time.monotonic() + 10
        while marker not in contents():
            remaining = max(0, deadline - time.monotonic())
            if not select.select([self.master], [], [], remaining)[0]:
                break
            try:
                data = os.read(self.master, 4096)
            except OSError as exc:
                if exc.errno != errno.EIO:
                    raise
                break
            if not data:
                break
            self.transcript += data
        self.assertIn(marker, contents()[-8192:])

    def test_quit_restores_terminal(self):
        self.start(None)
        os.write(self.master, b'q')
        self.assertEqual(self.process.wait(timeout=5), 0)
        self.read_until(b'\x1b[?1049l')
        self.assertEqual(termios.tcgetattr(self.master), self.original_mode)

    def test_launch_filmcraft_with_project_path(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            gui = work / 'filmcraft-fixture'
            gui.write_text('#!/bin/sh\nprintf "Opening project: %s\\n" "$1"\n', encoding='utf-8')
            gui.chmod(0o755)
            self.start(work, FILMCRAFT_GUI=str(gui))
            os.write(self.master, b'4')
            self.read_until(b'FilmCraft project path')
            os.write(self.master, b'edit with spaces.fcproj\n')
            self.read_until(b'Opening project: edit with spaces.fcproj')
            self.assertEqual(self.process.wait(timeout=5), 0)
            self.assertEqual(termios.tcgetattr(self.master), self.original_mode)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires FFmpeg and ffprobe')
    def test_render_from_other_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / 'project space.json').write_text(
                '{"width":160,"height":96,"scenes":[{"duration":0.25,"bg":"#c80"}]}', encoding='utf-8')
            self.start(work)
            os.write(self.master, b'\x1b[B\r')
            self.read_until(b'Storyboard path')
            self.assertIn(b'\x1b[?1049l', self.transcript)
            os.write(self.master, b'project space.json\n')
            self.read_until(b'Output path')
            os.write(self.master, b'rendered space.mp4\n')
            self.read_until(b'wrote rendered space.mp4')
            self.assertEqual(self.process.wait(timeout=5), 0)
            self.assertTrue((work / 'rendered space.mp4').is_file())
