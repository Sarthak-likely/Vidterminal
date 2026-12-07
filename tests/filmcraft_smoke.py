"""Optional integration test against an installed FilmCraft release, not a fixture."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / 'vidterminal.py')]


def call(args, **kw):
    process = subprocess.run(args, text=True, capture_output=True, timeout=120, **kw)
    if process.returncode:
        raise RuntimeError(f'{process.returncode}: {process.stderr or process.stdout}')
    return process.stdout


def main():
    status = json.loads(call([*CLI, 'filmcraft-status']))
    commands = json.loads(call([*CLI, 'filmcraft', 'commands', '--json']))
    assert {'timeline.place', 'file.newSequence'} <= {command['id'] for command in commands}
    with tempfile.TemporaryDirectory(prefix='vidterminal-real-filmcraft-') as tmp:
        directory = Path(tmp)
        clips = [directory / 'clip a.mp4', directory / 'clip b.mp4']
        for path, color in zip(clips, ('red', 'blue')):
            call(['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i', f'color={color}:size=160x96:rate=24:d=0.5',
                  '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(path)])
        project, png, movie = [directory / name for name in ('native.fcproj', 'frame.png', 'native.mp4')]
        output = json.loads(call([*CLI, 'filmcraft-project', *map(str, clips), '-o', str(project)]))
        assert output['ok'] and len(output['items']) == 2 and project.stat().st_size > 0
        engine = [*CLI, 'filmcraft', '--project', str(project)]
        inspected = json.loads(call([*engine, 'inspect', 'sequence']))
        tracks = inspected['video']
        assert any([clip['item'] for clip in track['items']] == output['items'] for track in tracks), inspected
        call([*engine, 'render', '--seconds', '0.25', '--out', str(png)])
        assert png.read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
        call([*engine, 'export', str(movie), '--gpu-rendering', 'off'])
        call(['ffmpeg', '-v', 'error', '-xerror', '-i', str(movie), '-f', 'null', '-'])
        requests = [
            {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
                'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'Vidterminal smoke', 'version': '1'}}},
            {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
        ]
        stdout = call([*engine, 'mcp'], input=''.join(json.dumps(msg) + '\n' for msg in requests))
        replies = {msg['id']: msg for line in stdout.splitlines() if 'id' in (msg := json.loads(line))}
        assert 'command_list' in {tool['name'] for tool in replies[2]['result']['tools']}, replies
    print(f'{status["cli"]["version"]}: {len(commands)} exposed commands; native timeline, PNG preview, MP4 export, and MCP verified')


if __name__ == '__main__':
    main()
