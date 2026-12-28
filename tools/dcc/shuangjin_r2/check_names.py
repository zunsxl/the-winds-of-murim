"""Does a file that leaves this computer name a folder of it or the person who made it? For check.py. Plain Python, no Blender.

The search leaves out blocks that hold nothing but numbers, because packed numbers read like a drive with folders by chance:
twelve bytes of a mesh on 02 in the GLB, thirteen bytes of a packed array on 12 in the FBX. Every text and every block that
could hold one stays in. A file this module cannot take apart is searched whole. The user's name is looked for in the whole file.
The owner approved the step for the FBX on 27 December 2026.
"""
import getpass
import json
import re
import struct

# A drive with two folders behind it, or anybody's home folder. One folder alone turns up by chance in packed pictures.
FOLDER = re.compile(rb'[A-Za-z]:[\\/]+(?:[\w .()+-]{2,80}[\\/]+){2}|[\\/](?:Users|home)[\\/]+[\w .-]{2,}')
FBX = b'Kaydara FBX Binary  \x00\x1a\x00'
SINGLE = {'Y': 2, 'C': 1, 'I': 4, 'F': 4, 'L': 8, 'D': 8}               # bytes of one value in an FBX
ARRAY = {'f': 4, 'd': 8, 'l': 8, 'i': 4, 'b': 1, 'c': 1}                # bytes of each value in an array of an FBX


def private(path, user=None):
    """How many places in a file name a folder of some computer or the person who made it. The places stay unprinted."""
    raw, name = path.read_bytes(), (user or getpass.getuser()).encode()
    return sum(len(FOLDER.findall(q)) for q in wordy(raw)) + (raw.count(name) if len(name) > 5 else 0)


def wordy(raw):
    """The pieces of a file that can hold a folder's name."""
    if raw[:4] == b'glTF':
        numbers = numbers_glb(raw)
    elif raw.startswith(FBX):
        try:
            numbers = numbers_fbx(raw)
        except (ValueError, KeyError, IndexError, struct.error):
            numbers = []
    else:
        numbers = []
    out, at = [], 0
    for low, high in sorted(numbers):
        out.append(raw[at:low])
        at = max(at, high)
    return [*out, raw[at:]]


def numbers_glb(raw):
    """Where a GLB keeps the numbers of its meshes, as (start, end). Pictures are not among them."""
    size = int.from_bytes(raw[12:16], 'little')
    doc, start, numbers = json.loads(raw[20:20 + size]), 28 + size, []
    for k in {a['bufferView'] for a in doc.get('accessors', []) if 'bufferView' in a} - {q.get('bufferView') for q in doc.get('images', [])}:
        view = doc['bufferViews'][k]
        numbers.append((start + view.get('byteOffset', 0), start + view.get('byteOffset', 0) + view['byteLength']))
    return numbers


def numbers_fbx(raw):
    """Where a binary FBX keeps its packed arrays of floats and whole numbers, as (start, end). ValueError if it does not add up."""
    head = '<QQQB' if struct.unpack_from('<I', raw, 23)[0] >= 7500 else '<IIIB'
    numbers, at = [], 27
    while at:
        at = _node(raw, at, head, numbers)
    return numbers


def _node(raw, at, head, numbers):
    """Reads one entry of an FBX with all below it. Returns where the next one starts, or 0 behind the last."""
    end, count, length, name = struct.unpack_from(head, raw, at)
    if not end:
        return 0
    p = at + struct.calcsize(head) + name
    stop = p + length
    for _ in range(count):
        kind = chr(raw[p])
        p += 1
        if kind in SINGLE:
            p += SINGLE[kind]
        elif kind in 'SR':
            p += 4 + struct.unpack_from('<I', raw, p)[0]
        else:
            many, packed, size = struct.unpack_from('<III', raw, p)
            size = size if packed else many * ARRAY[kind]
            p += 12
            if packed and kind in 'fdli':
                numbers.append((p, p + size))
            p += size
    if p != stop or not at < end <= len(raw):
        raise ValueError('an entry of the FBX does not add up')
    while p and p < end:
        p = _node(raw, p, head, numbers)
    return end
