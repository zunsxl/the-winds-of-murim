"""Focused coverage tests for spec and art quality gates.

Exercises genuine error branches, edge cases, contract violations, binary parsers,
and CLI entrypoints across art_inventory_gate, product_spec_gate,
requirements_architecture_gate, and art_quality_gate using fast in-memory/temp fixtures.
"""

from __future__ import annotations

import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gates import art_inventory_gate as ai_gate  # noqa: E402
from gates import art_quality_gate as aq_gate  # noqa: E402
from gates import product_spec_gate as ps_gate  # noqa: E402
from gates import requirements_architecture_gate as ra_gate  # noqa: E402
from gates.common import EXIT_BLOCKED, EXIT_FAIL, EXIT_PASS, GateReport  # noqa: E402


# ---------------------------------------------------------------------------
# Shared lightweight fixture helpers
# ---------------------------------------------------------------------------

def _write(root: Path, rel: str, content: str | bytes) -> Path:
    fp = root / rel
    fp.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        fp.write_bytes(content)
    else:
        fp.write_text(content, encoding="utf-8")
    return fp


def _run_cli(main_fn: Callable[[Optional[List[str]]], int], argv: List[str]) -> Tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main_fn(argv)
    return rc, buf.getvalue()


def _png_chunk(ctype: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)


def _build_png(
    width: int,
    height: int,
    *,
    color_type: int = 6,
    bit_depth: int = 8,
    pixel_fn: Optional[Callable[[int, int], Tuple[int, ...]]] = None,
    row_filters: Optional[Sequence[int]] = None,
    extra_chunks: Sequence[Tuple[bytes, bytes]] = (),
    srgb: bool = True,
) -> bytes:
    """Build a synthetic PNG with optional per-row filter types and ancillary chunks."""
    ihdr = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    chunks = [b"\x89PNG\r\n\x1a\n", _png_chunk(b"IHDR", ihdr)]
    if srgb:
        chunks.append(_png_chunk(b"sRGB", b"\x00"))
    for ctype, payload in extra_chunks:
        chunks.append(_png_chunk(ctype, payload))

    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    bpp = channels * (bit_depth // 8)
    stride = width * bpp
    plain_rows: List[bytes] = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            if pixel_fn is not None:
                vals = pixel_fn(x, y)
            elif color_type == 6:
                vals = (80, 110, 90, 255)
            elif color_type == 2:
                vals = (80, 110, 90)
            else:
                vals = (128,) * channels
            if bit_depth == 8:
                row.extend(vals[:channels])
            else:
                for v in vals[:channels]:
                    row.extend(struct.pack(">H", v))
        plain_rows.append(bytes(row))

    raw = bytearray()
    prev = bytes(stride)
    for y, cur in enumerate(plain_rows):
        ftype = row_filters[y % len(row_filters)] if row_filters else 0
        raw.append(ftype)
        if ftype == 0:
            raw.extend(cur)
        elif ftype == 1:
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                raw.append((cur[i] - left) & 0xFF)
        elif ftype == 2:
            for i in range(stride):
                raw.append((cur[i] - prev[i]) & 0xFF)
        elif ftype == 3:
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                raw.append((cur[i] - ((left + prev[i]) >> 1)) & 0xFF)
        elif ftype == 4:
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                up = prev[i]
                up_left = prev[i - bpp] if i >= bpp else 0
                raw.append((cur[i] - aq_gate._paeth_predictor(left, up, up_left)) & 0xFF)
        else:
            raw.extend(cur)
        prev = cur

    chunks.append(_png_chunk(b"IDAT", zlib.compress(bytes(raw), level=1)))
    chunks.append(_png_chunk(b"IEND", b""))
    return b"".join(chunks)


def _fbx_prop(ptype: str, val: object, *, compress: bool = False) -> bytes:
    scalar_fmts = {"Y": "<h", "I": "<i", "F": "<f", "D": "<d", "L": "<q"}
    if ptype in scalar_fmts:
        return ptype.encode("ascii") + struct.pack(scalar_fmts[ptype], val)
    if ptype == "C":
        return b"C" + bytes([1 if val else 0])
    if ptype == "S":
        raw = str(val).encode("utf-8")
        return b"S" + struct.pack("<I", len(raw)) + raw
    if ptype == "R":
        raw = bytes(val)  # type: ignore[arg-type]
        return b"R" + struct.pack("<I", len(raw)) + raw
    arr_fmts = {"f": "f", "d": "d", "i": "i", "l": "q", "b": "B"}
    if ptype in arr_fmts:
        seq = list(val)  # type: ignore[arg-type]
        packed = struct.pack(f"<{len(seq)}{arr_fmts[ptype]}", *seq) if seq else b""
        enc = 1 if compress else 0
        body = zlib.compress(packed) if compress else packed
        return ptype.encode("ascii") + struct.pack("<III", len(seq), enc, len(body)) + body
    raise ValueError(f"Unsupported synthetic FBX prop type: {ptype}")


def _fbx_node(
    name: str,
    props: Sequence[Tuple[str, object]],
    children: Sequence[Tuple[str, Sequence[Tuple[str, object]], Sequence[object]]],
    offset: int,
    *,
    version: int = 7400,
    compress_arrays: bool = False,
) -> bytes:
    is_64 = version >= 7500
    hdr_fmt = "<QQQB" if is_64 else "<IIIB"
    null_size = 25 if is_64 else 13
    nb = name.encode("utf-8")
    pb = b"".join(_fbx_prop(t, v, compress=compress_arrays) for t, v in props)
    cur = offset + null_size + len(nb) + len(pb)
    cb = bytearray()
    for ch in children:
        built = _fbx_node(
            ch[0],
            ch[1],
            ch[2],  # type: ignore[arg-type]
            cur,
            version=version,
            compress_arrays=compress_arrays,
        )
        cb.extend(built)
        cur += len(built)
    if children:
        cb.extend(b"\x00" * null_size)
        cur += null_size
    return struct.pack(hdr_fmt, cur, len(props), len(pb), len(nb)) + nb + pb + bytes(cb)


def _build_fbx_doc(
    top_nodes: Sequence[Tuple[str, Sequence[Tuple[str, object]], Sequence[object]]],
    *,
    version: int = 7400,
    compress_arrays: bool = False,
) -> bytes:
    header = aq_gate.FBX_MAGIC + struct.pack("<I", version)
    null_size = 25 if version >= 7500 else 13
    pos = len(header)
    out = bytearray(header)
    for name, props, children in top_nodes:
        built = _fbx_node(name, props, children, pos, version=version, compress_arrays=compress_arrays)
        out.extend(built)
        pos += len(built)
    out.extend(b"\x00" * null_size)
    return bytes(out)


def _simple_fbx_bytes(
    *,
    verts_cm: Sequence[float] = (0.0, 0.0, 0.0, 100.0, 0.0, 0.0, 0.0, 0.0, 180.0),
    indices: Sequence[int] = (0, 1, ~2),
    normals: Optional[Sequence[float]] = (0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0),
    uv_nodes: Optional[Sequence[Tuple[str, Sequence[Tuple[str, object]], Sequence[object]]]] = None,
    extra_geom_children: Sequence[Tuple[str, Sequence[Tuple[str, object]], Sequence[object]]] = (),
    extra_objects: Sequence[Tuple[str, Sequence[Tuple[str, object]], Sequence[object]]] = (),
    connections: Sequence[Tuple[int, int]] = (),
    up_axis: object = 2,
    unit_scale: object = 1.0,
    version: int = 7400,
    compress_arrays: bool = False,
) -> bytes:
    geom_children: List[Tuple[str, Sequence[Tuple[str, object]], Sequence[object]]] = [
        ("Vertices", [("d", list(verts_cm))], []),
        ("PolygonVertexIndex", [("i", list(indices))], []),
    ]
    if normals is not None:
        geom_children.append(("LayerElementNormal", [("I", 0)], [("Normals", [("d", list(normals))], [])]))
    if uv_nodes is None:
        geom_children.append(
            ("LayerElementUV", [("I", 0)], [("UV", [("d", [0.0, 0.0, 1.0, 0.0, 0.0, 1.0])], [])])
        )
    else:
        geom_children.extend(uv_nodes)
    geom_children.extend(extra_geom_children)

    gs = (
        "GlobalSettings",
        [],
        [
            (
                "Properties70",
                [],
                [
                    ("P", [("S", "UnitScaleFactor"), ("S", "double"), ("S", "Number"), ("S", ""), ("D" if isinstance(unit_scale, (int, float)) else "S", unit_scale)], []),
                    ("P", [("S", "UpAxis"), ("S", "int"), ("S", "Integer"), ("S", ""), ("I" if isinstance(up_axis, int) else "S", up_axis)], []),
                ],
            )
        ],
    )
    objs: List[Tuple[str, Sequence[Tuple[str, object]], Sequence[object]]] = [
        ("Geometry", [("L", 10), ("S", "SM_Test\x00\x01Geometry"), ("S", "Mesh")], geom_children),
        ("Material", [("L", 20), ("S", "M_Test\x00\x01Material"), ("S", "")], []),
        *extra_objects,
    ]
    top: List[Tuple[str, Sequence[Tuple[str, object]], Sequence[object]]] = [gs, ("Objects", [], objs)]
    if connections:
        conn_nodes = [("C", [("S", "OO"), ("L", src), ("L", dst)], []) for src, dst in connections]
        top.append(("Connections", [], conn_nodes))
    return _build_fbx_doc(top, version=version, compress_arrays=compress_arrays)


def _build_sfnt(tables: Sequence[Tuple[bytes, bytes]], *, magic: bytes = b"\x00\x01\x00\x00") -> bytes:
    num_tables = len(tables)
    cur_off = 12 + num_tables * 16
    records = bytearray()
    body = bytearray()
    for tag, payload in tables:
        records.extend(struct.pack(">4sIII", tag, 0, cur_off, len(payload)))
        body.extend(payload)
        cur_off += len(payload)
    return struct.pack(">4sHHHH", magic, num_tables, 16, 0, 0) + bytes(records) + bytes(body)


def _cmap_fmt12(groups: Sequence[Tuple[int, int]]) -> bytes:
    body = b"".join(struct.pack(">III", s, e, 1) for s, e in groups)
    sub = struct.pack(">HHIII", 12, 0, 16 + len(body), 0, len(groups)) + body
    return struct.pack(">HH", 0, 1) + struct.pack(">HHI", 3, 10, 12) + sub


BASE_PRODUCT_SPEC = """# The Winds of Murim v0.2.0 · Sample

**Status:** Approved

**Release goal.** Players can inspect a shrine aura.

## Features

| ID | Feature |
|---|---|
| F-01 | Shrine meditation |

## Controls

| ID | Input | Expected behavior |
|---|---|---|
| CE-1 | Press E | Starts meditation. |

## Edge cases

| ID | Situation | What the player experiences |
|---|---|---|
| EC-1 | Moving | Cancels meditation. |

## Art requirements

| ID | Item | Purpose · features | Variants (count) | Disposition | Direction |
|---|---|---|---|---|---|
| ART-001 | Shrine aura | Visual feedback · F-01 | 2 states | New | A · pale jade |

### ART-001 · Shrine aura

- **Variants (2):** idle, active.
- **Visual requirements:** clear over stone.
- **Acceptance:** release check 1 passes.

### Areas that need no art

| Area | Reason |
|---|---|
| Characters | Existing cast reused. |

## Release acceptance

1. **Meditate.** Press E near the shrine and verify the aura toggles.

## Out of scope

- Combat

## Open questions

None.
"""


BASE_TECH_SPEC = """# The Winds of Murim v0.2.0 · Technical spec

| | |
|---|---|
| Product spec | [v0.2.0](v0.2.0.md) |
| Implementation baseline | `1234567` |

## 1. Overview

Pure `MurimCore` rules and `MurimGame` aura view.

## 2. Art delivery contracts

### 2.1 ART-001 Shrine aura

- Path: `ArtSource/Shrine/T_Shrine_Aura.png`, 16x16 RGBA PNG.

## 3. Implementation tickets

| ID | Title | Scope and contract | Depends on | ACs | Checks |
|---|---|---|---|---|---|
| ARCH-001 | Core rules | `Source/MurimCore/Shrine/` | None | F-01, CE-1, EC-1 | T-CORE-01 |
| ARCH-002 | Aura view | `Source/MurimGame/Shrine/` | ARCH-001 | F-01, RC-1 | T-ENG-01 |

**Execution plan.**

| Group | Tickets | Parallel | Notes |
|---|---|---|---|
| 1 | ARCH-001 | — | Owns `Source/MurimCore/Shrine/`. |
| 2 | ARCH-002 | — | Owns `Source/MurimGame/Shrine/`. |

## 4. Test plan

### 4.1 Acceptance-criterion coverage

| Product AC | Spec | Ticket | Checks |
|---|---|---|---|
| F-01, CE-1, EC-1 | §1 | ARCH-001 | T-CORE-01 |
| RC-1 | §2.1 | ARCH-002 | T-ENG-01 |

### 4.2 Core tests

| ID | Setup | Expected |
|---|---|---|
| T-CORE-01 | Toggle state | Cleanly toggles. |

### 4.3 Engine tests

| ID | Setup | Expected |
|---|---|---|
| T-ENG-01 | Press E | Aura visible. |

## 5. Version

`Config/DefaultGame.ini` `ProjectVersion=0.2.0`

## 6. Risks and technical decisions

| Topic | Decision |
|---|---|
| Logs | No local paths. |
"""


# ---------------------------------------------------------------------------
# 1. Art Inventory Gate Coverage
# ---------------------------------------------------------------------------

class TestArtInventoryGateCoverage(unittest.TestCase):
    def test_missing_spec_missing_section_no_art_and_empty_table(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            missing = ai_gate.run_art_inventory_gate(repo / "absent.md", repo)
            self.assertEqual(missing.exit_code, EXIT_BLOCKED)

            no_sec = _write(repo, "no_sec.md", "# Spec\n\n## Features\n\n| ID | Feature |\n|---|---|\n| F-01 | A |\n")
            rep_no_sec = ai_gate.run_art_inventory_gate(no_sec, repo)
            self.assertEqual(rep_no_sec.decision, "FAIL")
            self.assertEqual([c.status for c in rep_no_sec.checks if c.check_id == "AI-1"], ["FAIL"])

            no_art = _write(repo, "no_art.md", "# Spec\n\n## Art requirements\n\nNo art changes are needed for this release.\n")
            rep_no_art = ai_gate.run_art_inventory_gate(no_art, repo)
            self.assertEqual(rep_no_art.decision, "PASS")
            self.assertEqual([c.status for c in rep_no_art.checks if c.check_id == "AI-2"], ["SKIP"])

            no_tbl = _write(repo, "no_tbl.md", "# Spec\n\n## Art requirements\n\n| Item | Count |\n|---|---|\n| Rock | 1 |\n")
            rep_no_tbl = ai_gate.run_art_inventory_gate(no_tbl, repo)
            self.assertEqual(rep_no_tbl.decision, "FAIL")
            self.assertTrue(any(f.check_id == "AI-1" for f in rep_no_tbl.findings))

    def test_id_variants_disposition_feature_links_acceptance_and_no_art_errors(self) -> None:
        spec_text = """# Spec v0.2.0

## Features

| ID | Feature |
|---|---|
| F-01 | Shrine |

## Art requirements

| ID | Item | Purpose · features | Variants (count) | Disposition | Direction |
|---|---|---|---|---|---|
| BAD-1 | Bad id | F-01 | 1 | New | A |
| ART-001 | First | F-01 | 2 states | New | A |
| ART-001 | Dup | No feat link | 1 | Bogus | A |
| ART-002 | Reuse no ref | F-99 | 1 | Reuse | A |
| ART-003 | Reuse repo path | F-01 | 1 | Reuse `ArtSource/Exists.png` | A |
| ART-004 | Modify missing path | F-01 | 1 | Modify `Content/Missing.uasset` | A |

### ART-001 · First

- **Variants:** several states, etc.
- **Notes:** plain note only.
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(repo, "ArtSource/Exists.png", b"\x00")
            spec = _write(repo, "v0.2.0.md", spec_text)
            rep = ai_gate.run_art_inventory_gate(spec, repo)
            self.assertEqual(rep.decision, "FAIL")
            by_check: Dict[str, List[str]] = {}
            for f in rep.findings:
                by_check.setdefault(f.check_id, []).append(f.message)

            self.assertTrue(any("Invalid art inventory ID" in m for m in by_check["AI-2"]))
            self.assertTrue(any("Duplicate art inventory ID" in m for m in by_check["AI-2"]))
            self.assertTrue(any("detail uses vague quantifier" in m for m in by_check["AI-3"]))
            self.assertTrue(any("invalid or missing Disposition" in m for m in by_check["AI-4"]))
            self.assertTrue(any("does not name the existing asset" in m for m in by_check["AI-4"]))
            self.assertTrue(any("Content/Missing.uasset" in m for m in by_check["AI-4"]))
            self.assertFalse(any("ArtSource/Exists.png" in m for m in by_check["AI-4"]))
            self.assertTrue(any("does not link to any Feature ID" in m for m in by_check["AI-6"]))
            self.assertTrue(any("undefined feature ID(s): F-99" in m for m in by_check["AI-6"]))
            self.assertTrue(any("missing visual requirements" in m for m in by_check["AI-6"]))
            self.assertTrue(any("missing per-item acceptance criteria" in m for m in by_check["AI-6"]))
            self.assertTrue(any("neither a `### ART-003`" in m for m in by_check["AI-6"]))
            self.assertTrue(any("Areas that need no art" in m for m in by_check["AI-7"]))

    def test_inline_acceptance_and_cli_markdown_and_json(self) -> None:
        spec_text = BASE_PRODUCT_SPEC.replace(
            "| ID | Item | Purpose · features | Variants (count) | Disposition | Direction |",
            "| ID | Item | Purpose · features | Variants (count) | Disposition | Direction | Acceptance |",
        ).replace(
            "| ART-001 | Shrine aura | Visual feedback · F-01 | 2 states | New | A · pale jade |",
            "| ART-001 | Shrine aura | Visual feedback · F-01 | 2 states | New | A · pale jade | RC-1 passes |",
        ).replace(
            "### ART-001 · Shrine aura\n\n- **Variants (2):** idle, active.\n- **Visual requirements:** clear over stone.\n- **Acceptance:** release check 1 passes.\n\n",
            "",
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = _write(repo, "docs/specs/v0.2.0.md", spec_text)
            _write(repo, "docs/decisions.md", "# Decisions\n")

            rc_md, out_md = _run_cli(ai_gate.main, ["--spec", str(spec), "--repo", str(repo)])
            self.assertEqual(rc_md, EXIT_PASS, out_md)
            self.assertIn("Gate: Art Inventory", out_md)

            rc_js, out_js = _run_cli(ai_gate.main, ["--spec", str(spec), "--repo", str(repo), "--format", "json"])
            self.assertEqual(rc_js, EXIT_PASS)
            self.assertEqual(json.loads(out_js)["decision"], "PASS")


# ---------------------------------------------------------------------------
# 2. Product Spec Gate Coverage
# ---------------------------------------------------------------------------

class TestProductSpecGateCoverage(unittest.TestCase):
    def test_structure_draft_open_questions_ids_soft_vague_links_art_and_decisions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Missing H1, invalid Status, missing Goal, missing required sections, empty art table
            bare = _write(
                repo,
                "docs/specs/v0.2.0.md",
                "**Status:** Mystery\n\n## Art requirements\n\nSome prose without ART IDs.\n",
            )
            rep_bare = ps_gate.run_product_spec_gate(bare, repo)
            self.assertEqual(rep_bare.decision, "FAIL")
            ps1_msgs = [f.message for f in rep_bare.findings if f.check_id == "PS-1"]
            self.assertTrue(any("top-level `#` title" in m for m in ps1_msgs))
            self.assertTrue(any("Status line" in m for m in ps1_msgs))
            self.assertTrue(any("Goal" in m for m in ps1_msgs))
            self.assertTrue(any("Required section `Features`" in m for m in ps1_msgs))
            ps3_msgs = [f.message for f in rep_bare.findings if f.check_id == "PS-3"]
            self.assertTrue(any("No Feature IDs" in m for m in ps3_msgs))
            self.assertTrue(any("No identifiable acceptance criteria" in m for m in ps3_msgs))
            self.assertTrue(any(f.check_id == "PS-7" for f in rep_bare.findings))

            # Draft spec: is_draft=True, TBD allowed in Open questions, PS-8 SKIP
            draft_txt = (
                BASE_PRODUCT_SPEC.replace("**Status:** Approved", "**Status:** Draft 1")
                .replace("## Open questions\n\nNone.", "## Open questions\n\n- TBD owner choice???")
            )
            draft_p = _write(repo, "docs/specs/v0.2.0-draft.md", draft_txt)
            rep_draft = ps_gate.run_product_spec_gate(draft_p, repo)
            self.assertEqual(rep_draft.decision, "PASS", rep_draft.to_markdown())
            self.assertEqual([c.status for c in rep_draft.checks if c.check_id == "PS-8"], ["SKIP"])

            # Approved spec with non-empty open questions, empty ID row, nested Controls subsection,
            # soft vague wording, external/internal/relative links (valid + broken), and missing decision entry
            _write(repo, "docs/specs/existing.md", "# Exists\n")
            _write(repo, "docs/decisions.md", "# Decisions\n## v0.1.0\n")
            rich_bad = (
                BASE_PRODUCT_SPEC.replace(
                    "| F-01 | Shrine meditation |",
                    "| F-01 | Shrine meditation |\n| | Blank ID row |",
                )
                .replace(
                    "## Controls\n\n| ID | Input | Expected behavior |\n|---|---|---|\n| CE-1 | Press E | Starts meditation. |",
                    "## Controls\n\n| ID | Input | Expected behavior |\n|---|---|---|\n| CE-1 | Press E | Feels intuitive and works smoothly. |\n\n### Controls detail\n\nExtra line.\n",
                )
                .replace(
                    "## Open questions\n\nNone.",
                    "## Open questions\n\n- Still deciding color.\n\n"
                    "[ext](https://example.com) [ok](#features) [bad](#nope) [doc](existing.md) [miss](missing.md) ![img](missing.png)\n",
                )
            )
            rich_p = _write(repo, "docs/specs/v0.2.0.md", rich_bad)
            rep_rich = ps_gate.run_product_spec_gate(rich_p, repo)
            self.assertEqual(rep_rich.decision, "FAIL")
            checks = {f.check_id for f in rep_rich.findings}
            self.assertTrue({"PS-2", "PS-4", "PS-6", "PS-8"}.issubset(checks), checks)
            ps6_msgs = [f.message for f in rep_rich.findings if f.check_id == "PS-6"]
            self.assertTrue(any("#nope" in m for m in ps6_msgs))
            self.assertTrue(any("relative link target `missing.md`" in m for m in ps6_msgs))
            self.assertTrue(any("relative image target `missing.png`" in m for m in ps6_msgs))

    def test_cli_markdown_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = _write(repo, "docs/specs/v0.2.0.md", BASE_PRODUCT_SPEC)
            _write(repo, "docs/decisions.md", "# Decisions\n## v0.2.0\nApproved.\n")

            rc_md, out_md = _run_cli(ps_gate.main, ["--spec", str(spec), "--repo", str(repo)])
            self.assertEqual(rc_md, EXIT_PASS, out_md)
            self.assertIn("Gate: Product Spec", out_md)

            rc_js, out_js = _run_cli(ps_gate.main, ["--spec", str(spec), "--repo", str(repo), "--format", "json"])
            self.assertEqual(rc_js, EXIT_PASS)
            self.assertEqual(json.loads(out_js)["decision"], "PASS")


# ---------------------------------------------------------------------------
# 3. Requirements & Architecture Gate Coverage
# ---------------------------------------------------------------------------

class TestRequirementsArchitectureGateCoverage(unittest.TestCase):
    def test_path_glob_brace_range_and_id_helpers(self) -> None:
        self.assertIn("AC-CAM-1", ra_gate._expand_all_reqs("Covers AC-CAM-1 and F-01"))
        self.assertEqual(ra_gate._normalize_path_pattern("././Source/A.cpp"), "Source/A.cpp")
        self.assertEqual(ra_gate._normalize_path_pattern(""), "")
        self.assertEqual(
            ra_gate._expand_braces("Source/{A,B}/{X,Y}.cpp"),
            ["Source/A/X.cpp", "Source/A/Y.cpp", "Source/B/X.cpp", "Source/B/Y.cpp"],
        )
        self.assertFalse(ra_gate._looks_like_repo_path("none"))
        self.assertFalse(ra_gate._looks_like_repo_path("has space"))
        self.assertTrue(ra_gate._looks_like_repo_path("VERSION"))
        self.assertTrue(ra_gate._looks_like_repo_path(".gitignore"))

        extracted = ra_gate._extract_paths_from_clause(
            "`Source/F01.cpp` - `Source/F03.cpp`, `Source/{A,B}.h`, `VERSION`, `n/a`"
        )
        self.assertEqual(
            extracted,
            {"Source/F01.cpp", "Source/F02.cpp", "Source/F03.cpp", "Source/A.h", "Source/B.h", "VERSION"},
        )

        self.assertFalse(ra_gate._matches_pattern("", "Source/A.cpp"))
        self.assertTrue(ra_gate._matches_pattern("Source/Core", "Source/Core/**"))
        self.assertFalse(ra_gate._matches_pattern("Source/Game/A.cpp", "Source/Core/*.cpp"))
        self.assertEqual(ra_gate._literal_suffix("Source/*.cpp"), ".cpp")
        self.assertEqual(ra_gate._literal_suffix("Source/Foo*"), "")
        self.assertEqual(ra_gate._literal_suffix("Source/Core/**"), "")
        self.assertFalse(ra_gate._paths_overlap("", "Source/A.cpp"))
        self.assertFalse(ra_gate._paths_overlap("Source/A/*.cpp", "Source/B/*.cpp"))
        self.assertFalse(ra_gate._paths_overlap("Source/*_a.cpp", "Source/*_b.cpp"))
        self.assertFalse(ra_gate._paths_overlap("Source/*.cpp", "Source/A.h"))
        self.assertTrue(ra_gate._paths_overlap("Source/A*1.cpp", "Source/*B1.cpp"))

    def test_product_spec_discovery_and_missing_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Missing tech spec -> BLOCKED
            rep_missing = ra_gate.run_requirements_architecture_gate(repo / "absent.md", None, repo, check_git=False)
            self.assertEqual(rep_missing.exit_code, EXIT_BLOCKED)

            # Non-versioned technical spec falls back to linked product spec (skipping https and #anchor)
            linked_prod = _write(repo, "docs/specs/custom_prod.md", BASE_PRODUCT_SPEC)
            custom_tech = _write(
                repo,
                "docs/specs/custom-technical-spec.md",
                BASE_TECH_SPEC.replace(
                    "[v0.2.0](v0.2.0.md)",
                    "[site](https://example.com) [top](#1-overview) [prod](custom_prod.md)",
                ),
            )
            rep_linked = ra_gate.run_requirements_architecture_gate(custom_tech, None, repo, check_git=False)
            self.assertEqual(rep_linked.decision, "PASS", rep_linked.to_markdown())
            self.assertEqual(ra_gate._find_product_spec(ra_gate._read_tech_spec(custom_tech)), linked_prod.resolve())

            # Non-technical file without Features/Art returns None -> blocked missing product spec
            orphan = _write(repo, "docs/specs/notes.md", "# Notes\n\n## Overview\n\nText.\n")
            self.assertIsNone(ra_gate._find_product_spec(ra_gate._read_tech_spec(orphan)))
            rep_orphan = ra_gate.run_requirements_architecture_gate(orphan, None, repo, check_git=False)
            self.assertEqual(rep_orphan.exit_code, EXIT_FAIL)
            self.assertTrue(rep_orphan.blocked_reasons)
            self.assertEqual([c.status for c in rep_orphan.checks if c.check_id == "RA-3"], ["BLOCKED"])

            # Technical spec whose header has no linked .md returns None from _linked_product_spec
            no_link_tech = _write(repo, "docs/specs/unlinked-technical-spec.md", "# Spec\n\nNo links.\n")
            self.assertIsNone(ra_gate._linked_product_spec(ra_gate._read_tech_spec(no_link_tech)))

    def test_header_baseline_git_tickets_plan_testplan_traceability_art_version_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            prod = _write(repo, "docs/specs/v0.2.0.md", BASE_PRODUCT_SPEC)
            # Case A: Missing baseline, missing sections, no ticket table, no plan table, no AC table,
            # no art contracts, no Version section, placeholders & broken links
            broken_tech = _write(
                repo,
                "docs/specs/v0.2.0-technical-spec.md",
                "# Broken Spec\n\nTBD item. [ext](https://example.com) [ok](#broken-spec) [bad](#nope) [miss](no_file.md)\n",
            )
            rep_a = ra_gate.run_requirements_architecture_gate(broken_tech, prod, repo, check_git=False)
            self.assertEqual(rep_a.decision, "FAIL")
            checks_a = {f.check_id for f in rep_a.findings}
            self.assertTrue({"RA-1", "RA-2", "RA-3", "RA-4", "RA-5", "RA-7", "RA-8", "RA-9"}.issubset(checks_a), checks_a)

            # Case B: Bad tickets (invalid ID, duplicate ID, empty scope, self-dep, undef dep),
            # missing ticket from plan, undefined check in AC row, orphan check, incomplete AC row,
            # heading-traced F-01, missing ART-002, Version section without ProjectVersion
            prod2_txt = BASE_PRODUCT_SPEC.replace(
                "| ART-001 | Shrine aura | Visual feedback · F-01 | 2 states | New | A · pale jade |",
                "| ART-001 | Shrine aura | Visual feedback · F-01 | 2 states | New | A · pale jade |\n"
                "| ART-002 | Bell | Visual feedback · F-01 | 1 | New | A |",
            )
            prod2 = _write(repo, "docs/specs/v0.2.0.md", prod2_txt)
            tech_b_txt = (
                BASE_TECH_SPEC
                .replace("## 1. Overview", "## 1. Overview (F-01)")
                .replace(
                    "| ARCH-001 | Core rules | `Source/MurimCore/Shrine/` | None | F-01, CE-1, EC-1 | T-CORE-01 |\n"
                    "| ARCH-002 | Aura view | `Source/MurimGame/Shrine/` | ARCH-001 | F-01, RC-1 | T-ENG-01 |",
                    "| BAD-1 | Invalid | `Source/A.cpp` | None | F-01 | T-CORE-01 |\n"
                    "| ARCH-001 | Core rules |  | ARCH-001, ARCH-999 | CE-1, EC-1 | T-CORE-01 |\n"
                    "| ARCH-001 | Dup | `Source/B.cpp` | None | F-01 | T-CORE-01 |\n"
                    "| ARCH-002 | Aura view | `Source/MurimGame/Shrine/` | None | RC-1 | T-ENG-01 |\n"
                    "| ARCH-003 | Unplanned | `Source/MurimGame/Extra/` | None | RC-1 | T-ENG-01 |",
                )
                .replace(
                    "| F-01, CE-1, EC-1 | §1 | ARCH-001 | T-CORE-01 |",
                    "| CE-1, EC-1 | — | ARCH-001 | T-CORE-01, T-ENG-99 |",
                )
                .replace(
                    "| T-ENG-01 | Press E | Aura visible. |",
                    "| T-ENG-01 | Press E | Aura visible. |\n| T-ENG-02 | Orphan check | Unused. |",
                )
                .replace("`Config/DefaultGame.ini` `ProjectVersion=0.2.0`", "Version text without key.")
            )
            tech_b = _write(repo, "docs/specs/v0.2.0-technical-spec.md", tech_b_txt)
            rep_b = ra_gate.run_requirements_architecture_gate(tech_b, prod2, repo, check_git=False)
            self.assertEqual(rep_b.decision, "FAIL")
            msgs_b = [f.message for f in rep_b.findings]
            self.assertTrue(any("Invalid ticket ID" in m for m in msgs_b))
            self.assertTrue(any("Duplicate ticket ID" in m for m in msgs_b))
            self.assertTrue(any("empty Scope/Contract cell" in m for m in msgs_b))
            self.assertTrue(any("depends on itself" in m for m in msgs_b))
            self.assertTrue(any("undefined ticket `ARCH-999`" in m for m in msgs_b))
            self.assertTrue(any("missing from Execution plan: ARCH-003" in m for m in msgs_b))
            self.assertTrue(any("AC coverage row references undefined check(s): T-ENG-99" in m for m in msgs_b))
            self.assertTrue(any("not linked from any ticket or AC row: T-ENG-02" in m for m in msgs_b))
            self.assertTrue(any("Incomplete traceability row" in m for m in msgs_b))
            self.assertFalse(any("not traced in technical spec coverage: F-01" in m for m in msgs_b))
            self.assertTrue(any("Missing art delivery contract(s) for: ART-002" in m for m in msgs_b))
            self.assertTrue(any("No `ProjectVersion`" in m for m in msgs_b))

            # Case C: Git baseline verification PASS and FAIL via mock + RA-7 SKIP when no product art
            prod_no_art = _write(
                repo,
                "docs/specs/v0.2.0-noart.md",
                BASE_PRODUCT_SPEC.replace(
                    "| ART-001 | Shrine aura | Visual feedback · F-01 | 2 states | New | A · pale jade |",
                    "",
                ),
            )
            tech_ok = _write(repo, "docs/specs/v0.2.0-technical-spec.md", BASE_TECH_SPEC)
            with mock.patch.object(ra_gate, "is_git_repo", return_value=True):
                with mock.patch.object(ra_gate, "git_commit_exists", return_value=True):
                    rep_git_ok = ra_gate.run_requirements_architecture_gate(tech_ok, prod_no_art, repo, check_git=True)
                self.assertEqual([c.status for c in rep_git_ok.checks if c.check_id == "RA-2"], ["PASS"])
                self.assertEqual([c.status for c in rep_git_ok.checks if c.check_id == "RA-7"], ["SKIP"])
                with mock.patch.object(ra_gate, "git_commit_exists", return_value=False):
                    rep_git_fail = ra_gate.run_requirements_architecture_gate(tech_ok, prod_no_art, repo, check_git=True)
                self.assertEqual([c.status for c in rep_git_fail.checks if c.check_id == "RA-2"], ["FAIL"])

    def test_cli_markdown_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            prod = _write(repo, "docs/specs/v0.2.0.md", BASE_PRODUCT_SPEC)
            tech = _write(repo, "docs/specs/v0.2.0-technical-spec.md", BASE_TECH_SPEC)

            rc_md, out_md = _run_cli(
                ra_gate.main, ["--spec", str(tech), "--product-spec", str(prod), "--repo", str(repo), "--no-git"]
            )
            self.assertEqual(rc_md, EXIT_PASS, out_md)
            self.assertIn("Gate: Requirements & Architecture", out_md)

            rc_js, out_js = _run_cli(
                ra_gate.main,
                ["--spec", str(tech), "--product-spec", str(prod), "--repo", str(repo), "--no-git", "--format", "json"],
            )
            self.assertEqual(rc_js, EXIT_PASS)
            self.assertEqual(json.loads(out_js)["decision"], "PASS")


# ---------------------------------------------------------------------------
# 4. Art Quality Gate — Parsers, Contract Expansion, and Math Helpers
# ---------------------------------------------------------------------------

class TestArtQualityParsersAndHelpersCoverage(unittest.TestCase):
    def test_path_import_texture_material_and_paragraph_helpers(self) -> None:
        self.assertEqual(aq_gate._resolve_rel_path("Props/T_A.png", "ArtSource/Props", "ArtSource"), "ArtSource/Props/T_A.png")
        self.assertEqual(aq_gate._resolve_rel_path("Sub/T_A.png", "ArtSource/Props", "ArtSource"), "ArtSource/Sub/T_A.png")
        self.assertEqual(aq_gate._resolve_rel_path("Sub/T_A.png", "ArtSource/Props", ""), "ArtSource/Props/Sub/T_A.png")
        self.assertEqual(aq_gate._resolve_rel_path("Props/T_A.png", "", "ArtSource/Props"), "ArtSource/Props/T_A.png")
        self.assertEqual(aq_gate._resolve_rel_path("T_Loose.png", "", ""), "T_Loose.png")

        imp = aq_gate._parse_import_clause("Nanite disabled, sRGB off", {})
        self.assertIs(imp["nanite"], False)
        self.assertIs(imp["srgb"], False)

        rule = aq_gate.TextureRule()
        aq_gate._apply_texture_clauses(rule, "16 x 16 RGB seamless left-right, top row is exactly #112233", True)
        self.assertEqual(rule.exact_top_hex, "112233")
        self.assertEqual((rule.import_settings["address_x"], rule.import_settings["address_y"]), ("Wrap", "Clamp"))

        self.assertIsNone(aq_gate._parse_max_materials(""))
        self.assertEqual(aq_gate._parse_max_materials("max_materials <= 3"), 3)
        self.assertEqual(aq_gate._parse_max_materials("4 material slots"), 4)

        g, t, s = aq_gate._split_rule_paragraphs("Intro\n\n   \n\n**Seamless tile rules.** RGB\n\n**Sprite rules.** RGBA")
        self.assertIn("Intro", g)
        self.assertIn("RGB", t)
        self.assertIn("RGBA", s)

    def test_closed_inventory_recipes_and_validation_guards(self) -> None:
        for recipe, expected_n in (("SJ0218A", 1102), ("SJ0218B", 1169), ("SJ0218C", 1108), ("SJ0219", 1220)):
            parsed = aq_gate.parse_art_contract(f"**Closed inventory `{recipe}`**")
            self.assertEqual(len(parsed.deliverables), expected_n, recipe)

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            with self.assertRaises(ValueError):
                aq_gate._preserve_v020_parent_rules("TEST", tdir / "missing.md")

            short_parent = _write(tdir, "short.md", "## ART-001 A\n- `ArtSource/T_A.png` 16x16 RGB\n")
            with self.assertRaises(ValueError):
                aq_gate._preserve_v020_parent_rules("TEST", short_parent)

            # 272 deliverables, all non-Shuangjin -> 272 preserved != 209
            rows = "\n".join(f"| `ArtSource/T_{i:03d}.png` | 16 x 16 RGB |" for i in range(272))
            many_parent = _write(tdir, "many.md", f"## ART-001 Bulk\n\n| File | Format |\n|---|---|\n{rows}\n")
            with self.assertRaises(ValueError):
                aq_gate._preserve_v020_parent_rules("TEST", many_parent)

        bad_fam = (("ART-020", "Streets/SM_A", 2, 1000, (1.0, 1.0, 1.0), 1, "none"),)
        with self.assertRaises(ValueError):
            aq_gate._build_sj_mesh_deliverables("R", bad_fam, {}, 8, 1)
        ok_fam = (("ART-020", "Streets/SM_A", 1, 1000, (1.0, 1.0, 1.0), 1, "none"),)
        with self.assertRaises(ValueError):
            aq_gate._build_sj_mesh_deliverables("R", ok_fam, {}, 8, 2)

        d1 = aq_gate.ArtDeliverable("ART-001", "texture", "Staging/T_A.png", "T_A.png", 1)
        with self.assertRaises(ValueError):
            aq_gate._finalize_closed_sj_contract("R", 2, aq_gate.ParsedArtContract(), [d1, d1])
        with self.assertRaises(ValueError):
            aq_gate._finalize_closed_sj_contract("R", 2, aq_gate.ParsedArtContract(), [d1])

    def test_contract_parsing_standalone_yup_companions_and_nontable_items(self) -> None:
        standalone = """Source files go under `ArtSource/`.

**Sprite rules.** RGBA; outer 2 px of the canvas are fully transparent.

**Common model rules.** FBX (binary), Y-up, each model has `<model>_albedo.png` beside it.

## ART-001 Rock
- **Destination:** `ArtSource/Props/`
Geometry extends 0.5 m below the origin.

| File | Height | Albedo | Notes |
|---|---|---|---|
| No asset token row | — | — | comment only |
| `SM_Rock_A.fbx` | 1.8 m | 16 x 16 RGB | ok |

## ART-002 Pair
- **Destination:** `ArtSource/UI/`

| Files | Size | Notes |
|---|---|---|
| `T_A.png` and `T_B.png` | 16 x 16 RGBA | trailing col |

## ART-003 Non-file
No image file.

## ART-004 Non-table Sprite
- **Destination:** `ArtSource/Sprites/`
- Sprite canvas 16 x 16, pivot `(8, 4)`
- No image file for debug overlay
- Wildcard `T_Skip_...png`
- `T_Hero_Sprite.png`

## ART-005 Non-table Model
- **Destination:** `ArtSource/Models/`
- `SM_Stand.fbx` height 1.5 m, <= 100 triangles
"""
        parsed = aq_gate.parse_art_contract(standalone)
        by_name = {d.filename: d for d in parsed.deliverables}
        self.assertIn("SM_Rock_A.fbx", by_name)
        self.assertEqual(by_name["SM_Rock_A.fbx"].model_rule.up_axis, "Y")
        self.assertEqual(by_name["SM_Rock_A.fbx"].model_rule.below_origin_m, 0.5)
        self.assertIn("SM_Rock_A_albedo.png", by_name)
        self.assertEqual(by_name["SM_Rock_A_albedo.png"].companion_of, "ArtSource/Props/SM_Rock_A.fbx")
        self.assertEqual(by_name["T_B.png"].texture_rule.width, 16)
        self.assertIn("T_Hero_Sprite.png", by_name)
        self.assertTrue(by_name["T_Hero_Sprite.png"].texture_rule.is_sprite)
        self.assertEqual(by_name["T_Hero_Sprite.png"].texture_rule.pivot_px, (8, 4))
        self.assertIn("SM_Stand.fbx", by_name)
        self.assertEqual(by_name["SM_Stand.fbx"].model_rule.max_triangles, 100)
        self.assertTrue(any("ART-003" in s for s in parsed.skipped_non_file_items))

    def test_png_parser_filters_metadata_errors_and_grayscale(self) -> None:
        # Exercise all 3 _paeth_predictor branches (a, b, c)
        self.assertEqual(aq_gate._paeth_predictor(10, 50, 50), 10)
        self.assertEqual(aq_gate._paeth_predictor(50, 10, 50), 10)
        self.assertEqual(aq_gate._paeth_predictor(10, 20, 15), 15)

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            # Missing file -> OSError branch
            self.assertFalse(aq_gate.inspect_png(tdir / "missing.png").valid)

            # Valid PNG exercising filters 0, 1, 2, 3, 4 + gAMA + tRNS + zTXt (ok & bad) + iTXt (plain, zlib, bad)
            extras = [
                (b"gAMA", struct.pack(">I", 45455)),
                (b"tRNS", b"\x00"),
                (b"zTXt", b"Author\x00\x00" + zlib.compress(b"Murim")),
                (b"zTXt", b"BrokenZ\x00\x00not-zlib"),
                (b"iTXt", b"Plain\x00\x00\x00en\x00Title\x00Hello"),
                (b"iTXt", b"Comp\x00\x01\x00en\x00Title\x00" + zlib.compress(b"World")),
                (b"iTXt", b"Watermark\x00\x01\x00en\x00\x00" + zlib.compress(b"Shutterstock Preview")),
                (b"iTXt", b"BadComp\x00\x01\x00en\x00Title\x00bad-zlib"),
                (b"iTXt", b"BadMethod\x00\x01\x01en\x00Title\x00" + zlib.compress(b"Ignored")),
            ]
            filtered_p = _write(
                tdir,
                "filtered.png",
                _build_png(
                    4,
                    5,
                    color_type=6,
                    pixel_fn=lambda x, y: ((x * 50) & 255, (y * 40) & 255, ((x + y) * 30) & 255, 255),
                    row_filters=(0, 1, 2, 3, 4),
                    extra_chunks=extras,
                    srgb=False,
                ),
            )
            info = aq_gate.inspect_png(filtered_p, need_pixels=True)
            self.assertTrue(info.valid, info.error)
            self.assertAlmostEqual(info.gamma or 0.0, 0.45455, places=4)
            self.assertTrue(info.has_trns)
            text_map = dict(info.text_chunks)
            self.assertEqual(text_map["Author"], "Murim")
            self.assertEqual(text_map["BrokenZ"], "")
            self.assertEqual(text_map["Plain"], "Hello")
            self.assertEqual(text_map["Comp"], "World")
            self.assertEqual(text_map["Watermark"], "Shutterstock Preview")
            self.assertEqual(text_map["BadComp"], "")
            self.assertEqual(text_map["BadMethod"], "")

            # Indexed + tRNS
            idx_p = _write(
                tdir,
                "idx.png",
                _build_png(2, 2, color_type=3, extra_chunks=[(b"tRNS", b"\x00")], srgb=False),
            )
            self.assertEqual(aq_gate.inspect_png(idx_p).channels, "Indexed+tRNS")

            # Error cases: truncated chunk, CRC mismatch, bad IHDR length, missing IEND, corrupt IDAT,
            # short decompressed IDAT, unsupported filter type 5
            trunc_p = _write(tdir, "trunc.png", aq_gate.PNG_SIG + struct.pack(">I4s", 100, b"IHDR") + b"\x00")
            self.assertIn("Truncated", aq_gate.inspect_png(trunc_p).error)

            bad_crc = bytearray(_build_png(2, 2))
            bad_crc[12] ^= 0xFF
            self.assertIn("CRC mismatch", aq_gate.inspect_png(_write(tdir, "crc.png", bytes(bad_crc))).error)

            bad_ihdr = _write(
                tdir, "ihdr.png", aq_gate.PNG_SIG + _png_chunk(b"IHDR", b"\x00" * 5) + _png_chunk(b"IEND", b"")
            )
            self.assertIn("Invalid IHDR", aq_gate.inspect_png(bad_ihdr).error)

            no_iend = _write(
                tdir,
                "no_iend.png",
                aq_gate.PNG_SIG + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)),
            )
            self.assertIn("Missing required", aq_gate.inspect_png(no_iend).error)

            bad_idat = _write(
                tdir,
                "bad_idat.png",
                aq_gate.PNG_SIG
                + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
                + _png_chunk(b"IDAT", b"not-compressed")
                + _png_chunk(b"IEND", b""),
            )
            self.assertIn("Corrupt PNG IDAT", aq_gate.inspect_png(bad_idat).error)

            short_idat = _write(
                tdir,
                "short_idat.png",
                aq_gate.PNG_SIG
                + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0))
                + _png_chunk(b"IDAT", zlib.compress(b"\x00\x01"))
                + _png_chunk(b"IEND", b""),
            )
            self.assertIn("Decompressed IDAT length", aq_gate.inspect_png(short_idat, need_pixels=True).error)

            bad_filt = _write(tdir, "bad_filt.png", _build_png(2, 2, color_type=2, row_filters=(5,)))
            self.assertIn("Unsupported PNG filter", aq_gate.inspect_png(bad_filt, need_pixels=True).error)

            # read_grayscale_png: valid 8-bit & 16-bit, invalid PNG, and non-grayscale error
            g8 = _write(tdir, "g8.png", _build_png(2, 2, color_type=0, bit_depth=8, srgb=False))
            self.assertEqual(aq_gate.read_grayscale_png(g8)[:3], (2, 2, 8))
            g16 = _write(tdir, "g16.png", _build_png(2, 2, color_type=0, bit_depth=16, srgb=False))
            self.assertEqual(aq_gate.read_grayscale_png(g16)[:3], (2, 2, 16))
            with self.assertRaises(RuntimeError):
                aq_gate.read_grayscale_png(tdir / "missing.png")
            with self.assertRaises(RuntimeError):
                aq_gate.read_grayscale_png(filtered_p)

    def test_fbx_parser_types_7500_uv_modes_connections_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            # Missing, tiny, and truncated/unsupported-prop binary FBX
            self.assertFalse(aq_gate.inspect_fbx(tdir / "missing.fbx").valid)
            self.assertIn("too small", aq_gate.inspect_fbx(_write(tdir, "tiny.fbx", b"short")).error)
            bad_prop_fbx = aq_gate.FBX_MAGIC + struct.pack("<I", 7400) + struct.pack("<IIIB", 45, 1, 2, 1) + b"N" + b"X\x00" + b"\x00" * 13
            self.assertIn("Unsupported FBX property", aq_gate.inspect_fbx(_write(tdir, "badp.fbx", bad_prop_fbx)).error)

            # Truncated array inside FBX
            trunc_arr = aq_gate.FBX_MAGIC + struct.pack("<I", 7400) + struct.pack("<IIIB", 54, 1, 13, 1) + b"A" + b"i" + struct.pack("<III", 4, 0, 2) + b"\x00\x00" + b"\x00" * 13
            self.assertIn("Truncated FBX array", aq_gate.inspect_fbx(_write(tdir, "trunca.fbx", trunc_arr)).error)

            # Rich FBX 7500 (64-bit) with compressed arrays, all prop types (Y/C/F/R/f/l/b/empty),
            # non-numeric GlobalSettings fallback, WindWeights, Connections + Model, Light, UVIndex ByVertice,
            # and non-standard UV layer indices (2, 3)
            extra_node = (
                "Misc",
                [("Y", 7), ("C", True), ("F", 1.5), ("R", b"\x01\x02"), ("f", [1.0, 2.0]), ("l", [10]), ("b", [1, 2]), ("i", [])],
                [],
            )
            uv_nodes = [
                (
                    "LayerElementUV",
                    [("I", 2)],
                    [
                        ("MappingInformationType", [("S", "ByVertice")], []),
                        ("UV", [("d", [0.0, 0.0, 0.5, 0.0, 0.0, 0.5])], []),
                        ("UVIndex", [("i", [0, 1, 2])], []),
                    ],
                ),
                ("LayerElementUV", [("I", 3)], [("UV", [("d", [0.1, 0.1, 0.9, 0.1, 0.1, 0.9])], [])]),
            ]
            fbx7500 = _simple_fbx_bytes(
                uv_nodes=uv_nodes,
                extra_geom_children=[("LayerElementColor", [("I", 0)], [("Name", [("S", "WindWeights")], [])])],
                extra_objects=[
                    extra_node,
                    ("Model", [("L", 30), ("S", "SM_Test\x00\x01Model"), ("S", "Mesh")], []),
                    ("NodeAttribute", [("L", 40), ("S", "Sun"), ("S", "Light")], []),
                ],
                connections=[(20, 30)],
                up_axis="not-int",
                unit_scale="not-float",
                version=7500,
                compress_arrays=True,
            )
            info75 = aq_gate.inspect_fbx(_write(tdir, "v7500.fbx", fbx7500))
            self.assertTrue(info75.valid, info75.error)
            self.assertTrue(info75.has_wind_weights)
            self.assertTrue(info75.has_light)
            self.assertTrue(info75.has_uv0)
            self.assertTrue(info75.has_uv1)
            self.assertEqual(info75.material_names, ["M_Test"])

            # UV layer indices (0, 2) + indexed ByPolygonVertex UV0
            uv_idx_poly = [
                (
                    "LayerElementUV",
                    [("I", 0)],
                    [
                        ("MappingInformationType", [("S", "ByPolygonVertex")], []),
                        ("UV", [("d", [0.0, 0.0, 1.0, 0.0])], []),
                        ("UVIndex", [("i", [0, 1, 0])], []),
                    ],
                ),
                ("LayerElementUV", [("I", 2)], [("UV", [("d", [0.0, 0.0, 0.5, 0.5])], [])]),
            ]
            info_idx = aq_gate.inspect_fbx(_write(tdir, "uvidx.fbx", _simple_fbx_bytes(uv_nodes=uv_idx_poly)))
            self.assertTrue(info_idx.has_uv0 and info_idx.has_uv1)

            # Direct _map_fbx_uv0_slots edge modes: empty pairs, empty polys, len(pairs)==num_verts, fallback
            self.assertEqual(aq_gate._map_fbx_uv0_slots([(0, 1, 2)], [0], 3, ([], None, "")), {})
            self.assertEqual(aq_gate._map_fbx_uv0_slots([], [], 0, ([(0.0, 0.0)], None, "")), {0: [(0.0, 0.0)]})
            # 2 triangles = 6 corners, 3 vertices, 3 pairs -> hits len(pairs) == num_verts branch
            res_verts = aq_gate._map_fbx_uv0_slots(
                [(0, 1, 2), (0, 2, 1)], [0, 0], 3, ([(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)], None, "")
            )
            self.assertEqual(len(res_verts[0]), 6)
            # 1 pair for 3 vertices / 3 corners -> hits final fallback
            res_fb = aq_gate._map_fbx_uv0_slots([(0, 1, 2)], [1], 3, ([(0.5, 0.5)], None, ""))
            self.assertEqual(res_fb, {1: [(0.5, 0.5)]})

    def test_font_parser_and_uv_math_helpers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            self.assertFalse(aq_gate.inspect_font(tdir / "missing.ttf").valid)
            self.assertIn("too small", aq_gate.inspect_font(_write(tdir, "tiny.ttf", b"123")).error)
            self.assertIn("Invalid TTF/OTF", aq_gate.inspect_font(_write(tdir, "bad.ttf", b"NOPE" + b"\x00" * 16)).error)
            self.assertIn(
                "Truncated SFNT",
                aq_gate.inspect_font(_write(tdir, "trunc.ttf", struct.pack(">4sHHHH", b"OTTO", 5, 16, 0, 0))).error,
            )

            # Valid OTF with cmap format 12
            otf_p = _write(tdir, "good.otf", _build_sfnt([(b"cmap", _cmap_fmt12([(0x0020, 0x007E)]))], magic=b"OTTO"))
            finfo = aq_gate.inspect_font(otf_p)
            self.assertTrue(finfo.valid)
            self.assertEqual(finfo.missing_codepoints(0x0020, 0x007E), [])

            # Truncated cmap subtable record and out-of-bounds subtable offset
            bad_cmap = struct.pack(">HH", 0, 2) + struct.pack(">HHI", 3, 1, 9999) + b"\x00\x00"
            finfo_tr = aq_gate.inspect_font(_write(tdir, "trcmap.ttf", _build_sfnt([(b"cmap", bad_cmap)])))
            self.assertTrue(finfo_tr.valid)
            self.assertEqual(finfo_tr.intervals, [])

        # triangle_uv_anisotropy & weighted_median
        self.assertAlmostEqual(
            aq_gate.triangle_uv_anisotropy((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 1.0, 0.0, 0.0, 1.0) or 0.0, 1.0, places=5
        )
        self.assertIsNone(aq_gate.triangle_uv_anisotropy((0.0, 0.0, 0.0), (0.0, 1.0, 0.0), 1.0, 0.0, 0.0, 1.0))
        self.assertIsNone(aq_gate.triangle_uv_anisotropy((1.0, 0.0, 0.0), (2.0, 0.0, 0.0), 1.0, 0.0, 0.0, 1.0))
        self.assertIsNone(aq_gate.triangle_uv_anisotropy((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 1.0, 0.0, 2.0, 0.0))
        self.assertEqual(aq_gate.weighted_median([]), 0.0)
        self.assertEqual(aq_gate.weighted_median([(10.0, 1.0), (20.0, 3.0)]), 20.0)
        self.assertEqual(aq_gate.weighted_median([(5.0, -1.0), (9.0, 0.0)]), 9.0)

        # _classify_uv0_slot_mode & _check_fbx_uv_rules (missing UV0, UV1 out of bounds)
        fbx_plain = aq_gate.FbxInfo(valid=True, has_uv0=False, has_uv1=True, uv1_min=(-0.5, 0.0), uv1_max=(1.5, 1.0))
        m_rule = aq_gate.ModelRule(uv0_wrap_slots=(0,), require_uv1=True)
        self.assertEqual(aq_gate._classify_uv0_slot_mode(m_rule, fbx_plain, 0), "Wrap")
        self.assertEqual(aq_gate._classify_uv0_slot_mode(m_rule, fbx_plain, 1), "Clamp")
        self.assertEqual(aq_gate._classify_uv0_slot_mode(aq_gate.ModelRule(), fbx_plain, 0), "Clamp")

        rep = GateReport(gate="AQ", target="t", _finding_prefix="AQ")
        d = aq_gate.ArtDeliverable("ART-001", "model", "ArtSource/SM_A.fbx", "SM_A.fbx", 1, model_rule=m_rule)
        self.assertEqual(aq_gate._check_fbx_uv_rules(rep, d, m_rule, fbx_plain), 2)


# ---------------------------------------------------------------------------
# 5. Art Quality Gate — Runner, Git Diff Mode, Error Branches, and CLI
# ---------------------------------------------------------------------------

class TestArtQualityGateRunnerCoverage(unittest.TestCase):
    def test_pixel_seams_top_hex_empty_alpha_pivot_gamma_and_ue_prefix(self) -> None:
        spec_txt = """# Spec
## Art delivery contracts
Source files go under `ArtSource/`. Credit in `ArtSource/ART_README.md`.

**Common texture rules.** PNG, 8 bits per channel, sRGB.

**Sprite rules.** RGBA with transparent background.

**Common model rules.** FBX (binary), Z-up, one mesh, one material slot.

### ART-001 TopRowAndSeamless
- **Destination:** `ArtSource/Sky/`
| File | Format | Notes |
|---|---|---|
| `T_Sky_Grad.png` | 16 x 16 RGB, seamless | top row is exactly `#AABBCC` |

### ART-002 EmptyAlphaAndPivot
- **Destination:** `ArtSource/UI/`
- **Import:** texture group UI, no mipmaps
| File | Canvas | Pivot |
|---|---|---|
| `T_Empty_Alpha.png` | 16 x 16 | `(50, 50)` |

### ART-003 SkeletalWrongPrefix
- **Destination:** `ArtSource/Chars/`
| File | Height | Triangles |
|---|---|---|
| `SM_Hero_Rig.fbx` (skeletal) | 1.8 m | <= 1 |

### ART-004 BadRefSource
- **Destination:** `docs/references/`
| File | Format |
|---|---|
| `docs/references/T_Ref.png` | 16 x 16 RGB |
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = _write(repo, "docs/specs/v0.2.0-technical-spec.md", spec_txt)
            _write(repo, "docs/decisions.md", "# Decisions\n")
            _write(repo, "ArtSource/ART_README.md", "# Credits\nART-001\n")  # missing ART-002, ART-003

            # Smooth 2D gradient from 0..255 on both axes triggers BOTH LR and TB seam discontinuity + top row hex mismatch + non-sRGB gamma
            grad_png = _build_png(
                16,
                16,
                color_type=2,
                pixel_fn=lambda x, y: (x * 17, y * 17, 100),
                extra_chunks=[(b"gAMA", struct.pack(">I", 100000))],
                srgb=False,
            )
            _write(repo, "ArtSource/Sky/T_Sky_Grad.png", grad_png)

            # All-zero alpha RGBA triggers empty alpha + out-of-canvas pivot (50, 50)
            empty_a = _build_png(16, 16, color_type=6, pixel_fn=lambda x, y: (10, 20, 30, 0))
            _write(repo, "ArtSource/UI/T_Empty_Alpha.png", empty_a)

            # Skeletal mesh with SM_ prefix + 2 triangles (exceeds max_triangles=1)
            two_tris = _simple_fbx_bytes(
                verts_cm=[0, 0, 0, 100, 0, 0, 0, 0, 180, 50, 50, 0],
                indices=[0, 1, ~2, 0, 3, ~2],
                normals=[0, 0, 1] * 4,
                uv_nodes=[("LayerElementUV", [("I", 0)], [("UV", [("d", [0, 0, 1, 0, 0, 1, 0.5, 0.5])], [])])],
            )
            _write(repo, "ArtSource/Chars/SM_Hero_Rig.fbx", two_tris)
            _write(repo, "docs/references/T_Ref.png", _build_png(16, 16, color_type=2))

            rep = aq_gate.run_art_quality_gate(spec, repo)
            self.assertEqual(rep.decision, "FAIL")
            msgs = "\n".join(f.message for f in rep.findings)
            self.assertIn("top row has", msgs)
            self.assertIn("left-right seam discontinuity", msgs)
            self.assertIn("top-bottom seam discontinuity", msgs)
            self.assertIn("completely transparent", msgs)
            self.assertIn("lies outside the 16x16 canvas", msgs)
            self.assertIn("non-sRGB gamma", msgs)
            self.assertIn("exceeds max 1", msgs)
            self.assertIn("expected `SK_`", msgs)
            self.assertIn("attempts to ship from `docs/references/`", msgs)
            self.assertIn("no credit/license entry", msgs)

    def test_git_diff_mode_and_empty_filters(self) -> None:
        spec_txt = "# Spec\n## Art delivery contracts\nSource files go under `ArtSource/`.\n### ART-001 A\n- `ArtSource/T_A.png` 16 x 16 RGB\n"
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = _write(repo, "spec.md", spec_txt)
            _write(repo, "ArtSource/T_A.png", _build_png(16, 16, color_type=2))

            # Only --base without --head -> BLOCKED
            self.assertEqual(aq_gate.run_art_quality_gate(spec, repo, base="HEAD~1").exit_code, EXIT_BLOCKED)

            # Not a git repo -> BLOCKED
            with mock.patch.object(aq_gate, "is_git_repo", return_value=False):
                self.assertEqual(
                    aq_gate.run_art_quality_gate(spec, repo, base="a", head="b").exit_code, EXIT_BLOCKED
                )

            # Invalid revisions -> BLOCKED
            with mock.patch.object(aq_gate, "is_git_repo", return_value=True):
                with mock.patch.object(aq_gate, "git_rev_parse", return_value=None):
                    self.assertEqual(
                        aq_gate.run_art_quality_gate(spec, repo, base="a", head="b").exit_code, EXIT_BLOCKED
                    )

                with mock.patch.object(aq_gate, "git_rev_parse", return_value="abc1234"):
                    # git_changed_files returns None -> BLOCKED
                    with mock.patch.object(aq_gate, "git_changed_files", return_value=None):
                        self.assertEqual(
                            aq_gate.run_art_quality_gate(spec, repo, base="a", head="b").exit_code, EXIT_BLOCKED
                        )
                    # No changed art files -> SKIP (PASS)
                    with mock.patch.object(aq_gate, "git_changed_files", return_value=["README.md"]):
                        rep_skip = aq_gate.run_art_quality_gate(spec, repo, base="a", head="b")
                        self.assertEqual(rep_skip.exit_code, EXIT_PASS)
                        self.assertEqual(rep_skip.checks[0].status, "SKIP")
                    # Changed art file -> PASS
                    with mock.patch.object(aq_gate, "git_changed_files", return_value=["ArtSource/T_A.png"]):
                        rep_hit = aq_gate.run_art_quality_gate(spec, repo, base="a", head="b")
                        self.assertEqual(rep_hit.exit_code, EXIT_PASS)
                    # Fallback contract_roots from contract.base_dir when rel_path has no slash
                    noslash_spec = _write(repo, "noslash.md", "# S\n## Art delivery contracts\nSource files go under `ArtSource/`.\n")
                    with mock.patch.object(aq_gate, "git_changed_files", return_value=["README.md"]):
                        rep_ns = aq_gate.run_art_quality_gate(noslash_spec, repo, base="a", head="b")
                        self.assertEqual(rep_ns.checks[0].status, "SKIP")

            # Empty contract and unmatched art_ids -> BLOCKED
            empty_spec = _write(repo, "empty.md", "# Empty\n")
            self.assertEqual(aq_gate.run_art_quality_gate(empty_spec, repo).exit_code, EXIT_BLOCKED)
            self.assertEqual(aq_gate.run_art_quality_gate(spec, repo, art_ids=["ART-999"]).exit_code, EXIT_BLOCKED)

    def test_aq2_fonts_empty_file_companion_escape_artdir_nan_and_outside_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_outer, tempfile.TemporaryDirectory() as tmp_repo:
            outer = Path(tmp_outer)
            repo = Path(tmp_repo)

            # Helper test for _resolve_supplied_path with art_dir
            art_dir = outer / "supplied"
            _write(art_dir, "ArtSource/A.png", b"x")
            _write(art_dir, "Sub/B.png", b"y")
            self.assertEqual(aq_gate._resolve_supplied_path(repo, art_dir, "ArtSource/A.png"), art_dir / "ArtSource/A.png")
            self.assertEqual(aq_gate._resolve_supplied_path(repo, art_dir, "ArtSource/Sub/B.png"), art_dir / "Sub/B.png")
            self.assertEqual(aq_gate._resolve_supplied_path(repo, art_dir, "ArtSource/Missing.png"), art_dir / "ArtSource/Missing.png")

            # Font AQ-2/AQ-6 branches: missing dir -> empty dir -> 2 fonts -> invalid font
            font_spec = _write(
                repo,
                "font.md",
                "# Spec\n## Art delivery contracts\n### ART-001 Font\n- **Destination:** `ArtSource/Fonts/`\n"
                "- **Typeface:** exactly one static (non-variable) `.ttf` covering U+0020-U+007E with `<font>-LICENSE.txt`.\n",
            )
            rep_f1 = aq_gate.run_art_quality_gate(font_spec, repo)
            self.assertTrue(any("font destination directory is missing" in f.message for f in rep_f1.findings))

            (repo / "ArtSource/Fonts").mkdir(parents=True)
            rep_f2 = aq_gate.run_art_quality_gate(font_spec, repo)
            self.assertTrue(any("has no `.ttf` or `.otf`" in f.message for f in rep_f2.findings))

            _write(repo, "ArtSource/Fonts/A.ttf", b"not-a-font")
            _write(repo, "ArtSource/Fonts/B.ttf", b"not-a-font")
            rep_f3 = aq_gate.run_art_quality_gate(font_spec, repo)
            self.assertTrue(any("requires exactly 1 font file, found 2" in f.message for f in rep_f3.findings))
            self.assertTrue(any(f.check_id == "AQ-6" and "invalid font" in f.message for f in rep_f3.findings))

            # Missing companion albedo, 0-byte file, path containment escape, NaN vertex bounds
            _write(outer, "escape.png", _build_png(16, 16, color_type=2))
            rel_escape = Path("..") / outer.name / "escape.png"
            # Build contract directly for escape + companion + 0-byte + NaN span checks
            _write(repo, "ArtSource/Zero.png", b"")
            nan_fbx = _simple_fbx_bytes(verts_cm=[float("nan"), 0.0, 0.0, 100.0, 0.0, 0.0, 0.0, 0.0, 100.0])
            _write(repo, "ArtSource/SM_Nan.fbx", nan_fbx)
            _write(art_dir, "ArtSource/T_Ok.png", _build_png(16, 16, color_type=2))
            dummy_spec = _write(repo, "dummy.md", "# Dummy\n")

            contract = aq_gate.ParsedArtContract(
                base_dir="ArtSource",
                deliverables=[
                    aq_gate.ArtDeliverable("ART-001", "texture", "ArtSource/Zero.png", "Zero.png", 1, texture_rule=aq_gate.TextureRule(16, 16, "RGB")),
                    aq_gate.ArtDeliverable("ART-002", "texture", "ArtSource/SM_X_albedo.png", "SM_X_albedo.png", 2, texture_rule=aq_gate.TextureRule(16, 16, "RGB"), companion_of="ArtSource/SM_X.fbx"),
                    aq_gate.ArtDeliverable("ART-003", "texture", rel_escape.as_posix(), "escape.png", 3, texture_rule=aq_gate.TextureRule(16, 16, "RGB")),
                    aq_gate.ArtDeliverable("ART-004", "model", "ArtSource/SM_Nan.fbx", "SM_Nan.fbx", 4, model_rule=aq_gate.ModelRule(max_span_xyz_m=(5.0, 5.0, 5.0))),
                ],
            )
            with mock.patch.object(aq_gate, "parse_art_contract", return_value=contract):
                rep_mix = aq_gate.run_art_quality_gate(dummy_spec, repo)
            msgs_mix = "\n".join(f.message for f in rep_mix.findings)
            self.assertIn("is empty (0 bytes)", msgs_mix)
            self.assertIn("missing companion albedo", msgs_mix)
            self.assertIn("escapes repository/art root", msgs_mix)
            self.assertIn("non-finite render vertex bounds", msgs_mix)

            # Also cover art_dir containment + outside-repo explicit_files in both normal & forbid_models modes
            ok_spec = _write(
                repo,
                "ok.md",
                "# Spec\n## Art delivery contracts\n**No 3D model files accepted.** Source files go under `ArtSource/`.\n"
                "### ART-001 Tile\n- `ArtSource/T_Ok.png` 16 x 16 RGB\n",
            )
            outside_png = _write(outer, "T_Outside.png", _build_png(16, 16, color_type=2))
            outside_fbx = _write(outer, "SM_Outside.fbx", b"x")
            rep_out = aq_gate.run_art_quality_gate(
                ok_spec, repo, art_dir=art_dir, paths=[str(art_dir / "ArtSource/T_Ok.png"), str(outside_png), str(outside_fbx)]
            )
            self.assertTrue(any(f.check_id == "AQ-2" and "T_Outside.png" in f.message for f in rep_out.findings))
            self.assertTrue(any(f.check_id == "AQ-5" and "SM_Outside.fbx" in f.message for f in rep_out.findings))

            # CLI markdown & json with --art-dir and --decisions
            dec = _write(repo, "docs/decisions.md", "# Decisions\n")
            rc_md, out_md = _run_cli(
                aq_gate.main,
                ["--spec", str(ok_spec), "--repo", str(repo), "--art-dir", str(art_dir), "--decisions", str(dec)],
            )
            self.assertEqual(rc_md, EXIT_PASS, out_md)
            self.assertIn("Gate: Art Quality", out_md)

            rc_js, out_js = _run_cli(
                aq_gate.main,
                ["--spec", str(ok_spec), "--repo", str(repo), "--art-dir", str(art_dir), "--format", "json"],
            )
            self.assertEqual(rc_js, EXIT_PASS)
            self.assertEqual(json.loads(out_js)["decision"], "PASS")


if __name__ == "__main__":
    unittest.main()
