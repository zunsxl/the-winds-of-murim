"""Take the folders of a computer out of a .blend file. The repository is public, and the study came with such paths.

  python tools/shuangjin/common/dcc.py blender tools/dcc/hero/character/clean_blend.py -- <file.blend>

build_rig.py does this to every rig it saves. Blender keeps the paths in text fields of fixed length: where a packed picture was
read from, which library a material came from, the last folder of a file window. Only those characters change, to the bare file
name. Every other byte of the unpacked file stays as it was, so mesh, weights, materials, pictures and joints cannot differ.
"""
import io
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ZSTD, SKIP, SEEK = b'\x28\xb5\x2f\xfd', 0x184D2A5E, 0x8F92EAB1
FRAME = 1 << 20
HOME = re.compile(rb'(?:[A-Za-z]:)?[\\/]+(?:Users|home)[\\/][^\0]*')
MARKS = ('\\Users\\', '/Users/', '/home/', '.t3\\', '.t3/', 'worktrees', 'twom-build')


def unpack(raw):
    import zstandard  # comes with Blender
    if raw[:4] != ZSTD:
        return raw
    return zstandard.ZstdDecompressor().stream_reader(io.BytesIO(raw), read_across_frames=True).read()


def pack(data):
    """Frames with the table Blender writes behind them, so it can still jump inside the file."""
    import zstandard
    press = zstandard.ZstdCompressor(level=3)
    parts = [data[i:i + FRAME] for i in range(0, len(data), FRAME)]
    frames = [press.compress(part) for part in parts]
    table = b''.join(struct.pack('<II', len(f), len(p)) for f, p in zip(frames, parts)) + struct.pack('<IBI', len(frames), 0, SEEK)
    return b''.join(frames) + struct.pack('<II', SKIP, len(table)) + table


def left_over(data, more=()):
    """Marks of a personal or working folder that are still there, in 8 or 16 bit text."""
    low, found = data.lower(), []
    for mark in (*MARKS, *more):
        for code in ('utf-8', 'utf-16-le', 'utf-16-be'):
            if mark.lower().encode(code) in low:
                found.append(f'{mark} ({code})')
    return found


def neutral(data):
    """The same bytes with every such path cut down to its file name. Returns the data and the names that remain."""
    project = '|'.join(re.escape(str(p)) for p in (ROOT, ROOT.as_posix())).encode()
    names = []

    def bare(found):
        path = found[0]
        name = re.split(rb'[\\/]', path)[-1]
        name = b'//' + (name if b'.' in name else b'')
        names.append(name.decode('utf8', 'replace'))
        return name.ljust(len(path), b'\0')

    data = re.sub(rb'(?:%s)[^\0]*' % project, bare, HOME.sub(bare, data))
    return data, names


def clean(path):
    before = unpack(path.read_bytes())
    after, names = neutral(before)
    if len(after) != len(before) or (left := left_over(after, (Path.home().name + '\\', Path.home().name + '/'))):
        raise ValueError(f'{path.name} still names a folder: {left}')
    path.write_bytes(pack(after))
    if unpack(path.read_bytes()) != after:
        raise ValueError(f'{path.name} was not packed correctly')
    return names


if __name__ == '__main__':
    print('HERO paths', clean(Path(sys.argv[-1])), flush=True)
