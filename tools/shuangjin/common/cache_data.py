"""Versioned, data-only Shuangjin build caches (.sjc), shared by Python and Blender.

The header is a tagged JSON tree. Numeric arrays follow in traversal order as
contiguous bytes. No offsets, filenames, dtype expressions or Python symbols
are resolved from the file. An incompatible cache must be regenerated.
"""
from __future__ import annotations

import json
import math
import random
import struct
import zlib

import numpy as np

from tools.shuangjin.common.meshkit import Mesh

_MAGIC = b"SJC\x01"
_HEADER = struct.Struct("<4sII")
_MAX_HEADER = 96 << 20
_MAX_SIZE = 512 << 20
_MAX_DEPTH = 64
_DTYPES = {d.str: d for order in "<>" for kind in
           ("?", "i1", "i2", "i4", "i8", "u1", "u2", "u4", "u8", "f2", "f4", "f8", "c8", "c16")
           for d in (np.dtype(order + kind),)}
_SCALARS = frozenset(dtype.type for dtype in _DTYPES.values())
_FIELDS = frozenset("name rng v c faces fuv fmat slots count hulls sockets".split())
_OPTIONAL = frozenset("sway meta smooth_deg crown".split())
_ITEM = ("prop", "e", "s", "z", "yaw", "base", "role", "kind", "scale", "tag", "pitch", "roll")


def _require(ok):
    if not ok:
        raise ValueError("invalid Shuangjin cache, regenerate it with the current builder")


def _mesh_types():
    # These modules also use this codec. Import their fixed classes only after initialization.
    from tools.shuangjin.arch.geo import Fast
    from tools.shuangjin.dressing.kit import Prop
    from tools.shuangjin.nature.geo import Flora
    return {"mesh": Mesh, "fast": Fast, "prop": Prop, "flora": Flora}


def _check_fields(kind, fields):
    required, allowed = _FIELDS, _OPTIONAL
    if kind == "prop":
        required = required.union(("tops", "mount", "flat", "tone", "sway"))
        allowed = allowed.union(("fn",))
        _require(fields.get("fn") is None)
    if kind == "flora":
        required = required.union(("np", "nrm"))
    _require(required <= fields.keys() <= required | allowed and type(fields["name"]) is str)
    _require(all(type(fields[k]) is list for k in ("v", "c", "faces", "fuv", "fmat", "slots", "hulls"))
             and type(fields["sockets"]) is dict and len(fields["v"]) == len(fields["c"])
             and len(fields["faces"]) == len(fields["fmat"]) == len(fields["fuv"]))


def _mesh_record(mesh):
    kind = next((tag for tag, cls in _mesh_types().items() if type(mesh) is cls), None)
    if kind is None:
        raise TypeError("unsupported mesh type")
    fields = vars(mesh).copy()
    _check_fields(kind, fields)
    _require(type(mesh.rng) is random.Random)
    fields["rng"] = mesh.rng.getstate()
    if kind == "flora":
        _require(type(mesh.np) is np.random.Generator and type(mesh.np.bit_generator) is np.random.PCG64)
        fields["np"] = mesh.np.bit_generator.state
    return kind, fields


def _restore_mesh(kind, fields):
    _check_fields(kind, fields)
    mesh = _mesh_types()[kind](fields["name"])
    state = fields["rng"]
    _require(type(state) is tuple and len(state) == 3 and state[0] == 3
             and type(state[1]) is tuple and len(state[1]) == 625 and all(type(i) is int for i in state[1])
             and (state[2] is None or type(state[2]) is float))
    mesh.rng.setstate(state)
    fields["rng"] = mesh.rng
    if kind == "flora":
        state = fields["np"]
        _require(type(state) is dict and state.get("bit_generator") == "PCG64"
                 and type(state.get("state")) is dict
                 and all(type(state["state"].get(k)) is int for k in ("state", "inc"))
                 and all(type(state.get(k)) is int for k in ("has_uint32", "uinteger")))
        mesh.np.bit_generator.state = state
        fields["np"] = mesh.np
    # Only the exact data fields above. No arbitrary attributes or class names.
    vars(mesh).update(fields)
    return mesh


def _primitive(value):
    if value is None or type(value) in (bool, str):
        return True
    if type(value) is int:
        _require(value.bit_length() <= 256)
        return True
    if type(value) is float:
        _require(math.isfinite(value))
        return True
    return False


def dumps(value) -> bytes:
    body = bytearray()

    def pack(obj, depth=0):
        _require(depth <= _MAX_DEPTH)
        if _primitive(obj):
            return obj
        cls = type(obj)
        if cls is list or cls is tuple:
            return ["list" if cls is list else "tuple", [pack(v, depth + 1) for v in obj]]
        if cls is dict:
            return ["dict", [[pack(k, depth + 1), pack(v, depth + 1)] for k, v in obj.items()]]
        if cls is np.ndarray or cls in _SCALARS:
            _require(obj.dtype.str in _DTYPES and obj.dtype.metadata is None and obj.ndim <= 32
                     and len(body) + obj.nbytes <= _MAX_SIZE)
            body.extend(obj.tobytes(order="C"))
            return ["array" if cls is np.ndarray else "scalar", obj.dtype.str, obj.shape]
        if isinstance(obj, Mesh):
            kind, fields = _mesh_record(obj)
            return [kind, pack(fields, depth + 1)]
        # The room composer requires SciPy, absent from Blender's Python.
        if cls.__name__ == "Item":
            from tools.shuangjin.dressing.compose import Item
            if cls is Item:
                return ["item", pack({k: getattr(obj, k) for k in _ITEM if hasattr(obj, k)}, depth + 1)]
        raise TypeError(f"unsupported Shuangjin cache type: {cls.__name__}")

    header = json.dumps(pack(value), separators=(",", ":"), allow_nan=False).encode("utf-8")
    _require(len(header) <= _MAX_HEADER and _HEADER.size + len(header) + len(body) <= _MAX_SIZE)
    checksum = zlib.crc32(body, zlib.crc32(header))
    return b"".join((_HEADER.pack(_MAGIC, len(header), checksum), header, body))


def loads(data: bytes):
    _require(type(data) is bytes and _HEADER.size <= len(data) <= _MAX_SIZE)
    magic, length, checksum = _HEADER.unpack_from(data)
    offset = _HEADER.size + length
    _require(magic == _MAGIC and length <= _MAX_HEADER and offset <= len(data))
    _require(zlib.crc32(memoryview(data)[_HEADER.size:]) == checksum)

    def unpack(node, depth=0):
        nonlocal offset
        _require(depth <= _MAX_DEPTH)
        if _primitive(node):
            return node
        _require(type(node) is list and node and type(node[0]) is str)
        tag = node[0]
        if tag in ("array", "scalar"):
            _require(len(node) == 3 and type(node[1]) is str and node[1] in _DTYPES)
            dtype, shape = _DTYPES[node[1]], node[2]
            _require(type(shape) is list and len(shape) <= 32 and (tag == "array" or not shape)
                     and all(type(n) is int and 0 <= n <= _MAX_SIZE for n in shape))
            count = math.prod(shape)
            end = offset + count * dtype.itemsize
            _require(end <= len(data))
            array = np.frombuffer(data, dtype=dtype, count=count, offset=offset).reshape(shape)
            offset = end
            return array.copy() if tag == "array" else array[()]
        _require(len(node) == 2 and type(node[1]) is list)
        values = node[1]
        if tag in ("list", "tuple"):
            items = [unpack(v, depth + 1) for v in values]
            return items if tag == "list" else tuple(items)
        if tag == "dict":
            result = {}
            for pair in values:
                _require(type(pair) is list and len(pair) == 2)
                key = unpack(pair[0], depth + 1)
                _require(key not in result)
                result[key] = unpack(pair[1], depth + 1)
            return result
        _require(tag in ("mesh", "fast", "prop", "flora", "item"))
        fields = unpack(values, depth + 1)
        _require(type(fields) is dict)
        if tag == "item":
            from tools.shuangjin.dressing.compose import Item
            _require(set(_ITEM[:10]) <= fields.keys() <= set(_ITEM))
            _require(isinstance(fields["yaw"], (int, float, np.integer, np.floating)))
            item = Item(*(fields[k] for k in _ITEM[:10]))
            for k in ("pitch", "roll"):
                if k in fields:
                    setattr(item, k, fields[k])
            return item
        return _restore_mesh(tag, fields)

    try:
        tree = json.loads(data[_HEADER.size:offset].decode("utf-8"))
        result = unpack(tree)
        _require(offset == len(data))
        return result
    except (TypeError, IndexError, KeyError, OverflowError, RecursionError) as exc:
        raise ValueError("malformed Shuangjin cache") from exc


def dump(value, file):
    file.write(dumps(value))


def load(file):
    # Avoid a half-gigabyte speculative allocation per parallel mesh builder.
    start = file.tell()
    size = file.seek(0, 2) - start
    file.seek(start)
    _require(0 <= size <= _MAX_SIZE)
    return loads(file.read(size))
