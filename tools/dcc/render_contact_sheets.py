#!/usr/bin/env python3
"""Headless Blender 5.2 1024x1024 OIDN-denoised Cycles turntable contact-sheet renderer (v0.1.3 PB-04).

Upgrades v0.1.1 380x380 12-sample CPU previews to 1024x1024 OpenImageDenoise (OIDN)
Cycles turntables at management camera pitches -28 deg, -45 deg, and -58 deg (>= 32 samples)
with automatic GPU acceleration when available and CPU-universal OIDN denoising.

Outputs strictly to gitignored Saved/Previews/DCC/ (NEVER committed):
  - Saved/Previews/DCC/ART-001-horizon.png        (3-tier SM_HorizonRidgeRing + SM_RidgeCloudBank_01)
  - Saved/Previews/DCC/ART-002-fullspan-water-meshes.png (1024x1024: NE springhead cap, point-bar WaterMask RGB, smooth pool overlap, -1260m outflow)
  - Saved/Previews/DCC/ART-003-deciduous.png      (3 deciduous trees: -28/-45/-58 deg + bare winter twigs)
  - Saved/Previews/DCC/ART-004-pines.png          (2 gnarled mountain pines: -28/-45/-58 deg)
  - Saved/Previews/DCC/ART-005-bamboo.png         (2 tall arching bamboo groves: -28/-45/-58 deg)
  - Saved/Previews/DCC/ART-006-groundcover.png    (5 groundcover variants: -28/-45/-58 deg)
  - Saved/Previews/DCC/ART-007-rocks-scree.png    (6 rock/cliff/boulder/scree variants: -28/-45/-58 deg)
  - Saved/Previews/DCC/ART-016-willows.png        (2 weeping willows: -28/-45/-58 deg + bare winter)
  - Saved/Previews/DCC/ART-017-debris-cobbles.png (4 woodland debris/cobble props: -28/-45/-58 deg)
  - Saved/Previews/DCC/ART-018-aquatic.png        (2 aquatic flora props: -28/-45/-58 deg at Z=0)

Shuangjin rig: 1.75 m eye level, three-quarter, rooftop and silhouette, 1024 square sheet.
  python tools/dcc/render_contact_sheets.py --only ART-020 --cpu
  python tools/dcc/render_contact_sheets.py --eye-level path.fbx --albedos slot0_D.png slot1_D.png
Supply albedos in slot order; adjacent _N/_ORM maps are auto-wired.

Run via Python wrapper:
  python tools/dcc/render_contact_sheets.py [--only ART-003,ART-004,...] [--res 1024] [--samples 32] [--cpu]
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


def _is_inside_blender() -> bool:
    try:
        import bpy  # noqa: F401
        return True
    except ImportError:
        return False


_DCC_DIR = Path(__file__).resolve().parent
if str(_DCC_DIR) not in sys.path:
    sys.path.insert(0, str(_DCC_DIR))

from dcc_env import load_env_local as _load_env_local, to_tool_path as _to_tool_path  # noqa: E402

TURNTABLE_VIEWS: Tuple[Tuple[str, float, float], ...] = (
    ("28", 28.0, -35.0),
    ("45", 45.0, 20.0),
    ("58", 58.0, 75.0),
)


CITY_VIEWS = ('eye', 'three-quarter', 'rooftop', 'silhouette')
MESH_VIEWS = (*CITY_VIEWS[:-1], 'back', 'underside', 'interior', 'silhouette')


def _city_options(parser):
    parser.add_argument('--eye-level', type=Path, help='Inspect a staged FBX at human scale')
    parser.add_argument('--albedos', type=Path, nargs='+', help='Albedos in material slot order')
    parser.add_argument('--eye-height', type=float, default=1.75, help='Camera height in metres (1.6 to 2.0)')


def _sheet_definitions() -> Dict[str, Tuple[str, str, List[Tuple[str, str]], int]]:
    def _tri(prefix: str, label: str) -> List[Tuple[str, str]]:
        return [
            (f"{label} (-28 deg / Close)", f"{prefix}_28.png"),
            (f"{label} (-45 deg / Mid)", f"{prefix}_45.png"),
            (f"{label} (-58 deg / Overview)", f"{prefix}_58.png"),
        ]

    return {
        "ART-001": (
            "ART-001-horizon.png",
            "ART-001 / ART-008 — 3-Tier SM_HorizonRidgeRing (720 m) & SM_RidgeCloudBank_01 (1024x1024 OIDN)",
            [
                ("Horizon Ring North Vista (-28 deg)", "art001_north.png"),
                ("Horizon Ring South Gorge (-28 deg)", "art001_south.png"),
                ("Horizon Ring Aerial 3-Band (-45 deg)", "art001_aerial.png"),
                ("SM_RidgeCloudBank_01 (-28 deg)", "art001_cloud_28.png"),
            ],
            2,
        ),
        "ART-002": (
            "ART-002-fullspan-water-meshes.png",
            "ART-002 FULL-SPAN WATER MESHES (v0.1.5) - Springhead Cap, Point-Bar WaterMask RGB, C1 Pool & -1260m Outflow",
            [
                ("1. NE Springhead Grotto Cap (+585m)", "art002_springhead.png"),
                ("2. S-Meander Point-Bars (WaterMask RGB)", "art002_meander_mask.png"),
                ("3. Natural Pool C1 poly_smin Overlap (-340m)", "art002_pool_confluence.png"),
                ("4. Southern Gorge Outflow Bend (-1260m)", "art002_south_outflow.png"),
            ],
            2,
        ),
        "ART-003": (
            "ART-003-deciduous-2slot.png",
            "ART-003 2-SLOT DECIDUOUS TREES — 1024x1024 OIDN Turntable (-28 / -45 / -58 deg) + Bare Winter",
            [
                *_tri("art003_d01", "Decid_01"),
                ("Decid_01 Bare Winter (-28 deg)", "art003_d01_winter.png"),
                *_tri("art003_d02", "Decid_02"),
                ("Decid_02 Bare Winter (-28 deg)", "art003_d02_winter.png"),
                *_tri("art003_d03", "Decid_03 Blossom"),
                ("Decid_03 Bare Winter (-28 deg)", "art003_d03_winter.png"),
            ],
            4,
        ),
        "ART-004": (
            "ART-004-pines-2slot.png",
            "ART-004 2-SLOT HUANGSHAN SENTINEL PINES (18k-28k tris) — 1024x1024 OIDN (-28 / -45 / -58 deg)",
            [
                *_tri("art004_p01", "Pine_01 (16.5m)"),
                *_tri("art004_p02", "Pine_02 Ridge (13.0m)"),
            ],
            3,
        ),
        "ART-005": (
            "ART-005-bamboo-2slot.png",
            "ART-005 2-SLOT BAMBOO GROVES (T_Bark_Bamboo + T_Leaf_Bamboo) — 1024x1024 OIDN (-28 / -45 / -58 deg)",
            [
                *_tri("art005_b01", "Bamboo_01 (13.5m)"),
                *_tri("art005_b02", "Bamboo_02 (11.0m)"),
            ],
            3,
        ),
        "ART-006": (
            "ART-006-geometry-grass-wildflowers.png",
            "ART-006 OPAQUE 3D GEOMETRY GRASS & CUPPED WILDFLOWERS — 1024x1024 OIDN (-28 / -45 / -58 deg)",
            [
                *_tri("art006_g01", "Grass_01 Opaque 3D (0.65m)"),
                *_tri("art006_ct01", "ClearingTurf_01 Opaque 3D (0.24m)"),
                *_tri("art006_wf01", "Wildflower_01 Cupped (0.48m)"),
                *_tri("art006_r01", "Reed_01 (1.50m)"),
                *_tri("art006_s01", "Shrub_01 (1.20m)"),
            ],
            3,
        ),
        "ART-007": (
            "ART-007-nanite-karst-cliffs.png",
            "ART-007 NANITE KARST LIMESTONE CLIFFS (150k-350k), BOULDERS & SCREE (40k-80k) — 1024x1024 OIDN",
            [
                *_tri("art007_c01", "Cliff_01 (20.0m)"),
                *_tri("art007_c02", "Cliff_02 (14.0m)"),
                *_tri("art007_b01", "Boulder_01 (3.2m)"),
                *_tri("art007_b02", "Boulder_02 (1.9m)"),
                *_tri("art007_sc01", "Scree_01 (3.5m)"),
                *_tri("art007_sc02", "Scree_02 (2.2m)"),
            ],
            3,
        ),
        "ART-016": (
            "ART-016-willows-2slot.png",
            "ART-016 2-SLOT RIVERSIDE WEEPING WILLOWS — 1024x1024 OIDN (-28 / -45 / -58 deg) + Bare Winter",
            [
                *_tri("art016_w01", "Willow_01 (12.5m)"),
                ("Willow_01 Bare Winter (-28 deg)", "art016_w01_winter.png"),
                *_tri("art016_w02", "Willow_02 (10.0m)"),
                ("Willow_02 Bare Winter (-28 deg)", "art016_w02_winter.png"),
            ],
            4,
        ),
        "ART-017": (
            "ART-017-debris-cobbles.png",
            "ART-017 WOODLAND DEBRIS & SHORELINE COBBLES — 1024x1024 OIDN (-28 / -45 / -58 deg)",
            [
                *_tri("art017_f01", "Fern_01 (0.65m)"),
                *_tri("art017_l01", "FallenLog_01 (0.75m)"),
                *_tri("art017_gs01", "GroundStone_01 (0.55m)"),
                *_tri("art017_cs01", "CobbleScatter_01 (0.28m)"),
            ],
            3,
        ),
        "ART-018": (
            "ART-018-aquatic.png",
            "ART-018 CALM-POOL AQUATIC FLORA — 1024x1024 OIDN Turntable (-28 / -45 / -58 deg at Z=0)",
            [
                *_tri("art018_wl01", "WaterLily_01"),
                *_tri("art018_sr01", "SubmergedRush_01"),
            ],
            3,
        ),
    }


def compose_silhouettes(out_dir: Path) -> None:
    """Pair management and side views using the neutral Cycles RGBA tiles."""
    from PIL import Image, ImageDraw, ImageOps

    canvas = Image.new('RGB', (1024, 1024), (205, 211, 213))
    draw = ImageDraw.Draw(canvas)
    pairs = [('Bamboo', 'art005_b'), ('Willow', 'art016_w'), ('Deciduous', 'art003_d')]
    rows = [[(f'{prefix}0{i}_{angle}', f'{label} 0{i} / {angle}')
             for i in (1, 2) for angle in ('45', 'side')] for label, prefix in pairs]
    rows.append([(f'art003_d03_{angle}', f'Blossom 03 / {angle}') for angle in ('28', '45', '58', 'side')])
    for r, row in enumerate(rows):
        for c, (stem, caption) in enumerate(row):
            x, y = c * 256, r * 256
            with Image.open(out_dir / '_tiles' / f'{stem}.png') as tile:
                bounds = tile.getchannel('A').getbbox()
                if not bounds:
                    raise ValueError(f'Empty silhouette: {stem}')
                cutout = ImageOps.contain(tile.crop(bounds), (246, 227), Image.Resampling.LANCZOS)
                canvas.paste(cutout, (x + (256-cutout.width)//2, y + (236-cutout.height)//2), cutout)
            draw.rectangle((x, y+236, x+255, y+255), fill=(30, 34, 42))
            draw.text((x+8, y+239), caption, fill=(228, 223, 214))
    canvas.save(out_dir / 'ART-003-005-016-silhouettes.png')


def _wrapper_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render v0.1.3 1024x1024 OIDN Cycles turntable contact sheets to Saved/Previews/DCC/."
    )
    parser.add_argument("--only", default="", help="Optional comma-separated sheet IDs e.g. ART-003,ART-004")
    parser.add_argument("--res", type=int, default=1024, help="Per-tile render resolution (default: 1024)")
    parser.add_argument("--samples", type=int, default=32, help="Cycles samples per tile (default: 32)")
    parser.add_argument("--cpu", action="store_true", help="Force Cycles CPU execution instead of auto-GPU")
    parser.add_argument(
        "--workers",
        type=int,
        default=0,
        help="Parallel Blender sheet workers (default: 1 on GPU, up to host concurrency limit on --cpu)",
    )
    parser.add_argument('--silhouettes', action='store_true', help='Render and assemble the Phase E neutral sheet')
    parser.add_argument('--compose-silhouettes', action='store_true', help='Assemble existing neutral tiles only')
    parser.add_argument("--out-dir", default="Saved/Previews/DCC", help="Output directory relative to repo root")
    _city_options(parser)
    args = parser.parse_args()
    if not 1.6 <= args.eye_height <= 2.0:
        parser.error('--eye-height must be 1.6 to 2.0 metres')
    if args.eye_level:
        if args.only or args.silhouettes or not args.albedos:
            parser.error('--eye-level needs --albedos and is independent of --only/--silhouettes')
        args.only = 'EYE'
    return args


def _blender_command(args: argparse.Namespace, blender_bin: str, repo_root: Path, raw_dir: Path, only_arg: str) -> List[str]:
    is_win = blender_bin.lower().endswith(".exe")
    built = [
        blender_bin,
        "--background",
        "--factory-startup",
        "-t", "2",
        "--python-exit-code",
        "1",
        "--python",
        _to_tool_path(Path(__file__), is_win),
        "--",
        "--repo",
        _to_tool_path(repo_root, is_win),
        "--tiles-dir",
        _to_tool_path(raw_dir, is_win),
        "--res",
        str(max(128, args.res)),
        "--samples",
        str(max(8, args.samples)),
    ]
    if is_win:
        built.extend(['-NoProfile', '-NonInteractive'])
    built.extend(['--eye-height', str(args.eye_height)])
    if args.eye_level:
        built.extend(['--eye-level', _to_tool_path(args.eye_level.resolve(), is_win), '--albedos'])
        built.extend(_to_tool_path(p.resolve(), is_win) for p in args.albedos)
    if only_arg:
        built.extend(["--only", only_arg])
    if args.cpu:
        built.append("--cpu")
    if args.silhouettes:
        built.append("--silhouettes")
    return built


def _invoke_blender(command: List[str], only_arg: str) -> List[str]:
    """Render one job. Returns the lines that name its device and tiles."""
    proc = subprocess.run(command, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=3600)
    if proc.returncode != 0:
        detail = (proc.stdout + "\n" + proc.stderr).strip()
        raise RuntimeError(f"Blender render failed ({proc.returncode}) for '{only_arg or 'ALL'}':\n{detail}")
    return [ln for ln in proc.stdout.splitlines() if ln.startswith(("[TILE]", "[CYCLES]"))]


def _load_tiles(sid: str, tiles: Sequence[Tuple[str, str]], raw_dir: Path) -> List[Tuple[str, Any]]:
    """The rendered tiles of one sheet with their labels, silhouettes in the two flat colours of the city sheets."""
    from PIL import Image

    loaded = []
    for lbl, fn in tiles:
        fp = raw_dir / fn
        if fp.is_file():
            with Image.open(fp) as raw_im:
                if lbl == 'silhouette':
                    alpha = raw_im.getchannel('A')
                    if not alpha.getbbox():
                        raise ValueError(f'Empty silhouette: {fp}')
                    image = Image.new('RGB', raw_im.size, '#f3eacb')
                    image.paste('#152b2d', (0, 0, *raw_im.size), alpha)
                else:
                    image = raw_im.convert('RGB')
                loaded.append((lbl, image))
        elif sid in ('EYE', 'ART-020'):
            raise FileNotFoundError(fp)
    return loaded


def _compose_views(loaded, eye_height: float):
    """Two columns of 512 px tiles, labelled inside the picture. Returns the sheet and its tile size, like the two below."""
    from PIL import Image, ImageDraw

    tw = th = 512
    cw, ch = 1024, th*((len(loaded)+1)//2)
    canvas = Image.new('RGB', (cw, ch))
    draw = ImageDraw.Draw(canvas)
    for i, (label, tile) in enumerate(loaded):
        x, y = (i % 2) * tw, (i // 2) * th
        canvas.paste(tile.resize((tw, th), Image.Resampling.LANCZOS), (x, y))
        if label == 'eye':
            label += f' {eye_height:g} m'
        draw.text((x + 9, y + 8), label, fill='white', stroke_width=2, stroke_fill='#132826')
    return canvas, tw, th


def _compose_square(loaded, title: str, cols: int):
    """Contracted exact 1024x1024 4-up diagnostic contact sheet (v0.1.5 ARCH-003)."""
    from PIL import Image, ImageDraw

    cw, ch = 1024, 1024
    pad = 8
    hdr = 32
    lbl_h = 20
    tw = (cw - (cols + 1) * pad) // cols  # 500
    rows = math.ceil(len(loaded) / float(cols))
    th = (ch - hdr - (rows + 1) * pad - rows * lbl_h) // rows  # 464
    canvas = Image.new("RGB", (cw, ch), (22, 25, 30))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 10), title, fill=(242, 234, 218))
    for idx, (lbl, im) in enumerate(loaded):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (tw + pad)
        y0 = hdr + pad + r * (th + lbl_h + pad)
        resized = im.resize((tw, th), Image.Resampling.LANCZOS)
        draw.rectangle([x0 - 1, y0 - 1, x0 + tw + 1, y0 + th + lbl_h + 1], outline=(78, 86, 98))
        canvas.paste(resized, (x0, y0))
        draw.rectangle([x0, y0 + th, x0 + tw, y0 + th + lbl_h], fill=(30, 34, 42))
        draw.text((x0 + 6, y0 + th + 4), lbl, fill=(228, 223, 214))
    return canvas, tw, th


def _compose_turntable(loaded, title: str, cols: int):
    """Tiles at their own size in a labelled grid."""
    from PIL import Image, ImageDraw

    tw, th = loaded[0][1].size
    rows = math.ceil(len(loaded) / float(cols))
    pad = 16
    hdr = 48
    lbl_h = 28
    cw = cols * (tw + pad) + pad
    ch = hdr + rows * (th + lbl_h + pad) + pad
    canvas = Image.new("RGB", (cw, ch), (22, 25, 30))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 16), title, fill=(242, 234, 218))
    for idx, (lbl, im) in enumerate(loaded):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (tw + pad)
        y0 = hdr + r * (th + lbl_h + pad)
        draw.rectangle([x0 - 1, y0 - 1, x0 + tw + 1, y0 + th + lbl_h + 1], outline=(78, 86, 98))
        canvas.paste(im, (x0, y0))
        draw.rectangle([x0, y0 + th, x0 + tw, y0 + th + lbl_h], fill=(30, 34, 42))
        draw.text((x0 + 8, y0 + th + 6), lbl, fill=(228, 223, 214))
    return canvas, tw, th


def _render_tiles(commands: Dict[str, List[str]], workers: int) -> None:
    """Run the Blender jobs, up to `workers` at a time, and print their lines in the order of the sheets."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(_invoke_blender, command, sid): sid for sid, command in commands.items()}
        tile_logs = {futs[fut]: fut.result() for fut in as_completed(futs)}
    for sid in commands:
        for line in tile_logs[sid]:
            print(f"  {line}")


def _add_view_sheet(sheets: Dict[str, Any], args: argparse.Namespace) -> None:
    """Add the sheet of one staged FBX, or the city sheet, which only runs by name."""
    stem = args.eye_level.stem if args.eye_level else 'ART-020'
    views = MESH_VIEWS if args.eye_level else CITY_VIEWS
    tiles = [(view, f'{stem}_{view}.png') for view in views]
    sheets['EYE' if args.eye_level else 'ART-020'] = (f'{stem}-views.png', stem, tiles, 2)


def _write_sheet(sid: str, sheet, loaded, args: argparse.Namespace, out_dir: Path, repo_root: Path) -> None:
    out_name, title, _, cols = sheet
    if sid in ('EYE', 'ART-020'):
        canvas, tw, th = _compose_views(loaded, args.eye_height)
    elif sid == "ART-002":
        canvas, tw, th = _compose_square(loaded, title, cols)
    else:
        canvas, tw, th = _compose_turntable(loaded, title, cols)
    out_p = out_dir / out_name
    canvas.save(out_p, format="PNG")
    rel_out = out_p.relative_to(repo_root).as_posix() if out_p.is_relative_to(repo_root) else out_p.name
    print(f"[PREVIEW] Saved {rel_out} ({canvas.width}x{canvas.height}, tile={tw}x{th})")


def _choose_sheets(args: argparse.Namespace) -> Tuple[Dict[str, Any], set]:
    """All sheets this call knows, and the IDs asked for. An empty set means all."""
    sheets = _sheet_definitions()
    only_set = {tok.strip().upper() for tok in args.only.split(",") if tok.strip()}
    if args.eye_level or 'ART-020' in only_set:
        _add_view_sheet(sheets, args)
    return sheets, only_set


def _render_jobs(args: argparse.Namespace, selected_sids: List[str], host_limit: int, command_for) -> None:
    """Render in one Blender, or on the CPU in one per sheet up to the limit of this host."""
    cpu_cap = min(host_limit, max(1, os.cpu_count() or 2))
    eff_workers = args.workers if args.workers > 0 else (cpu_cap if args.cpu else 1)

    use_parallel = eff_workers > 1 and not args.silhouettes and len(selected_sids) > 1
    print(
        f"[PREVIEW] Rendering {args.res}x{args.res} OIDN Cycles contact sheets "
        f"({args.samples} samples, workers={eff_workers if use_parallel else 1})..."
    )
    jobs = selected_sids if use_parallel else [args.only]
    commands = {job: command_for(job) for job in jobs}
    _render_tiles(commands, min(eff_workers, len(jobs)) if use_parallel else 1)


def _run_wrapper() -> int:
    args = _wrapper_args()
    if args.compose_silhouettes:
        compose_silhouettes(Path(args.out_dir))
        return 0
    if args.silhouettes:
        args.only = 'ART-003,ART-005,ART-016'
    sheets, only_set = _choose_sheets(args)
    unknown_sheets = sorted(only_set - set(sheets))
    if unknown_sheets:
        print(
            f"ERROR: Unknown sheet ID(s) {unknown_sheets} (valid: {', '.join(sorted(sheets))})",
            file=sys.stderr,
        )
        return 2

    repo_root = Path(__file__).resolve().parents[2]
    env_local = _load_env_local(repo_root)
    blender_bin = os.environ.get("BLENDER_BIN") or env_local.get("BLENDER_BIN", "")
    if not blender_bin or not Path(blender_bin).is_file():
        print("ERROR: BLENDER_BIN not found in .env.local", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir) if Path(args.out_dir).is_absolute() else (repo_root / args.out_dir)
    raw_dir = out_dir / "_tiles"
    raw_dir.mkdir(parents=True, exist_ok=True)

    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from tools.shuangjin.common.dcc import host_tool_limit
    selected_sids = [sid for sid in sheets if (not only_set or sid in only_set)]
    _render_jobs(args, selected_sids, host_tool_limit(root=repo_root), lambda job: _blender_command(args, blender_bin, repo_root, raw_dir, job))

    if args.silhouettes:
        compose_silhouettes(out_dir)
        return 0
    for sid, sheet in sheets.items():
        if only_set and sid not in only_set:
            continue
        loaded = _load_tiles(sid, sheet[2], raw_dir)
        if loaded:
            _write_sheet(sid, sheet, loaded, args, out_dir, repo_root)
    return 0


def _wire_dx_normal_map(nt: bpy.types.NodeTree, n_path: Path, strength: float = 0.85):
    """Load a UE5 DirectX (-Y) normal map and flip G -> OpenGL (+Y) for Cycles."""
    import bpy
    img_n = nt.nodes.new("ShaderNodeTexImage")
    img_n.image = bpy.data.images.load(str(n_path), check_existing=True)
    img_n.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = strength
    nt.links.new(img_n.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    return nmap.outputs["Normal"]


def _wire_orm_roughness_ao(
    nt: bpy.types.NodeTree,
    orm_path: Path,
    base_color_out,
    bsdf: bpy.types.Node,
    ao_strength: float = 0.45,
):
    """Wire _ORM.G -> Roughness and gently blend _ORM.R horizon AO into Base Color."""
    import bpy
    img_orm = nt.nodes.new("ShaderNodeTexImage")
    img_orm.image = bpy.data.images.load(str(orm_path), check_existing=True)
    img_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(img_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = ao_strength
    nt.links.new(base_color_out, mix_ao.inputs[6])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs[7])
    return mix_ao.outputs[2]


def _import_render_mesh(fbx_path: Path, raw_ue5_space: bool = False) -> bpy.types.Object:
    import bpy
    before = set(bpy.context.scene.objects)
    if raw_ue5_space:
        # Exported with use_space_transform=False in Z-up centimeters; preserve exact world axes.
        bpy.ops.import_scene.fbx(
            filepath=str(fbx_path),
            use_manual_orientation=True,
            axis_forward="Y",
            axis_up="Z",
            bake_space_transform=False,
        )
    else:
        bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    render_obj = None
    for obj in list(set(bpy.context.scene.objects) - before):
        if obj.type != "MESH":
            continue
        if obj.name.upper().startswith(("UCX_", "UCP_", "UBX_", "USP_")):
            bpy.data.objects.remove(obj, do_unlink=True)
        else:
            render_obj = obj
    assert render_obj is not None, f"No render mesh imported from {fbx_path}"
    return render_obj


def _build_solid_material(
    name: str,
    tex_d: Path,
    tex_n: Optional[Path] = None,
    tex_orm: Optional[Path] = None,
    roughness: float = 0.84,
) -> bpy.types.Material:
    import bpy
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(tex_d), check_existing=True)
    col_out = img.outputs["Color"]
    if tex_orm is not None:
        col_out = _wire_orm_roughness_ao(nt, tex_orm, col_out, bsdf, ao_strength=0.45)
    nt.links.new(col_out, bsdf.inputs["Base Color"])
    if tex_n is not None:
        nt.links.new(_wire_dx_normal_map(nt, tex_n, strength=0.85), bsdf.inputs["Normal"])
    return mat


def _wire_foliage_alpha(nt, sep, img_leaf, mix_alpha, winter_bare: bool, pure_foliage_slot: bool) -> None:
    """Clip the leaf cards by their alpha. Bark stays solid, and bare winter crowns show no cards at all."""
    if winter_bare:
        if pure_foliage_slot:
            mix_alpha.inputs["Fac"].default_value = 0.0
        else:
            inv_b = nt.nodes.new("ShaderNodeMath")
            inv_b.operation = "LESS_THAN"
            inv_b.inputs[1].default_value = 0.5
            nt.links.new(sep.outputs["Blue"], inv_b.inputs[0])
            nt.links.new(inv_b.outputs["Value"], mix_alpha.inputs["Fac"])
    else:
        alpha_clip = nt.nodes.new("ShaderNodeMath")
        alpha_clip.operation = "GREATER_THAN"
        alpha_clip.inputs[1].default_value = 0.38
        nt.links.new(img_leaf.outputs["Alpha"], alpha_clip.inputs[0])

        if pure_foliage_slot:
            nt.links.new(alpha_clip.outputs["Value"], mix_alpha.inputs["Fac"])
        else:
            is_bark = nt.nodes.new("ShaderNodeMath")
            is_bark.operation = "LESS_THAN"
            is_bark.inputs[1].default_value = 0.5
            nt.links.new(sep.outputs["Blue"], is_bark.inputs[0])

            max_a = nt.nodes.new("ShaderNodeMath")
            max_a.operation = "MAXIMUM"
            nt.links.new(alpha_clip.outputs["Value"], max_a.inputs[0])
            nt.links.new(is_bark.outputs["Value"], max_a.inputs[1])
            nt.links.new(max_a.outputs["Value"], mix_alpha.inputs["Fac"])


def _build_foliage_material(
    name: str,
    leaf_set: Tuple[Path, Optional[Path], Optional[Path]],
    bark_set: Optional[Tuple[Path, Optional[Path], Optional[Path]]],
    winter_bare: bool = False,
    apply_root_ao: bool = False,
    pure_foliage_slot: bool = False,
) -> bpy.types.Material:
    import bpy
    leaf_d, leaf_n, leaf_orm = leaf_set
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.62

    # Flip shading normal on backfaces (even with DirectX NormalMap) so two-sided foliage cards
    # never shade black from behind in Cycles, plus subtle translucent mix matching UE5 TwoSidedFoliage.
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    raw_norm_out = _wire_dx_normal_map(nt, leaf_n, strength=0.65) if leaf_n is not None else geom.outputs["Normal"]
    v_neg = nt.nodes.new("ShaderNodeVectorMath")
    v_neg.operation = "SCALE"
    v_neg.inputs["Scale"].default_value = -1.0
    nt.links.new(raw_norm_out, v_neg.inputs[0])
    mix_n = nt.nodes.new("ShaderNodeMix")
    mix_n.data_type = "VECTOR"
    nt.links.new(geom.outputs["Backfacing"], mix_n.inputs["Factor"])
    nt.links.new(raw_norm_out, mix_n.inputs[4])
    nt.links.new(v_neg.outputs["Vector"], mix_n.inputs[5])
    nt.links.new(mix_n.outputs[1], bsdf.inputs["Normal"])

    trans = nt.nodes.new("ShaderNodeBsdfTranslucent")
    nt.links.new(mix_n.outputs[1], trans.inputs["Normal"])
    mix_sss = nt.nodes.new("ShaderNodeMixShader")
    mix_sss.inputs["Fac"].default_value = 0.22
    nt.links.new(bsdf.outputs["BSDF"], mix_sss.inputs[1])
    nt.links.new(trans.outputs["BSDF"], mix_sss.inputs[2])

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_alpha = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(transp.outputs["BSDF"], mix_alpha.inputs[1])
    nt.links.new(mix_sss.outputs["Shader"], mix_alpha.inputs[2])
    nt.links.new(mix_alpha.outputs["Shader"], out.inputs["Surface"])

    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "WindWeights"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vcol.outputs["Color"], sep.inputs["Color"])

    img_leaf = nt.nodes.new("ShaderNodeTexImage")
    img_leaf.image = bpy.data.images.load(str(leaf_d), check_existing=True)
    leaf_col_out = img_leaf.outputs["Color"]

    if leaf_orm is not None:
        leaf_col_out = _wire_orm_roughness_ao(nt, leaf_orm, leaf_col_out, bsdf, ao_strength=0.35)

    if apply_root_ao:
        ao_ramp = nt.nodes.new("ShaderNodeMapRange")
        ao_ramp.inputs["To Min"].default_value = 0.52
        ao_ramp.inputs["To Max"].default_value = 1.00
        nt.links.new(vcol.outputs["Alpha"], ao_ramp.inputs["Value"])
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 1.0
        nt.links.new(leaf_col_out, mix_ao.inputs[6])
        nt.links.new(ao_ramp.outputs["Result"], mix_ao.inputs[7])
        leaf_col_out = mix_ao.outputs[2]

    if (not pure_foliage_slot) and bark_set is not None and bark_set[0].is_file():
        img_bark = nt.nodes.new("ShaderNodeTexImage")
        img_bark.image = bpy.data.images.load(str(bark_set[0]), check_existing=True)
        mix_col = nt.nodes.new("ShaderNodeMix")
        mix_col.data_type = "RGBA"
        nt.links.new(sep.outputs["Blue"], mix_col.inputs["Factor"])
        nt.links.new(img_bark.outputs["Color"], mix_col.inputs[6])
        nt.links.new(leaf_col_out, mix_col.inputs[7])
        final_col = mix_col.outputs[2]
        sss_gate = nt.nodes.new("ShaderNodeMath")
        sss_gate.operation = "MULTIPLY"
        sss_gate.inputs[1].default_value = 0.22
        nt.links.new(sep.outputs["Blue"], sss_gate.inputs[0])
        nt.links.new(sss_gate.outputs["Value"], mix_sss.inputs["Fac"])
    else:
        final_col = leaf_col_out

    nt.links.new(final_col, bsdf.inputs["Base Color"])
    nt.links.new(final_col, trans.inputs["Color"])

    _wire_foliage_alpha(nt, sep, img_leaf, mix_alpha, winter_bare, pure_foliage_slot)
    return mat


def _build_opaque_grass_material(
    name: str,
    root_rgb: Tuple[float, float, float] = (0.14, 0.24, 0.08),
    tip_rgb: Tuple[float, float, float] = (0.38, 0.56, 0.17),
) -> bpy.types.Material:
    """Build 100% opaque two-sided sunlit grass blade material matching UE5 M_MurimGrass (PC-03)."""
    import bpy
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.44
    trans = nt.nodes.new("ShaderNodeBsdfTranslucent")
    mix_sss = nt.nodes.new("ShaderNodeMixShader")
    mix_sss.inputs["Fac"].default_value = 0.24
    nt.links.new(bsdf.outputs["BSDF"], mix_sss.inputs[1])
    nt.links.new(trans.outputs["BSDF"], mix_sss.inputs[2])
    nt.links.new(mix_sss.outputs["Shader"], out.inputs["Surface"])

    uv_n = nt.nodes.new("ShaderNodeUVMap")
    uv_n.uv_map = "UVMap"
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv_n.outputs["UV"], sep_uv.inputs["Vector"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs[6].default_value = (*root_rgb, 1.0)
    mix_col.inputs[7].default_value = (*tip_rgb, 1.0)
    nt.links.new(sep_uv.outputs["Y"], mix_col.inputs["Factor"])

    nt.links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(mix_col.outputs[2], trans.inputs["Color"])
    return mat


def _assign_foliage_materials(
    obj: bpy.types.Object,
    tag: str,
    leaf_set: Tuple[Path, Optional[Path], Optional[Path]],
    bark_set: Optional[Tuple[Path, Optional[Path], Optional[Path]]],
    winter_bare: bool = False,
    apply_root_ao: bool = False,
) -> None:
    """Bind both single-slot legacy FBXs and 2-slot (Slot 0 Bark Wrap + Slot 1 Foliage Clamp) FBXs."""
    n_slots = len(obj.data.materials)
    if n_slots >= 2 and bark_set is not None and bark_set[0].is_file():
        obj.data.materials[0] = _build_solid_material(
            f"Mat_{tag}_Bark",
            bark_set[0],
            tex_n=bark_set[1],
            tex_orm=bark_set[2],
            roughness=0.86,
        )
        obj.data.materials[1] = _build_foliage_material(
            f"Mat_{tag}_Leaf",
            leaf_set,
            None,
            winter_bare=winter_bare,
            apply_root_ao=apply_root_ao,
            pure_foliage_slot=True,
        )
    else:
        obj.data.materials.clear()
        obj.data.materials.append(
            _build_foliage_material(
                f"Mat_{tag}",
                leaf_set,
                bark_set,
                winter_bare=winter_bare,
                apply_root_ao=apply_root_ao,
                pure_foliage_slot=False,
            )
        )


def _strip_leaf_cards_for_winter(obj: bpy.types.Object) -> None:
    import bmesh
    mesh = obj.data
    cattr = mesh.color_attributes.get("WindWeights")
    if cattr is None:
        return
    leaf_poly_indices = {
        p.index
        for p in mesh.polygons
        if sum(cattr.data[li].color[2] for li in p.loop_indices) / max(1, len(p.loop_indices)) >= 0.5
    }
    bm_w = bmesh.new()
    bm_w.from_mesh(mesh)
    bm_w.faces.ensure_lookup_table()
    leaf_faces = [f for f in bm_w.faces if f.index in leaf_poly_indices]
    bmesh.ops.delete(bm_w, geom=leaf_faces, context="FACES")
    bm_w.to_mesh(mesh)
    mesh.update()
    bm_w.free()


def _wire_streambed(nt, bsdf, mask_path: Path, color_rgba) -> None:
    """Rock on the steep slopes and pale cobbles along the painted stream bed."""
    import bpy

    img_sb = nt.nodes.new("ShaderNodeTexImage")
    img_sb.image = bpy.data.images.load(str(mask_path), check_existing=True)
    img_sb.image.colorspace_settings.name = "Non-Color"
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    rock_ramp = nt.nodes.new("ShaderNodeMapRange")
    rock_ramp.inputs["From Min"].default_value = 0.72
    rock_ramp.inputs["From Max"].default_value = 0.90
    rock_ramp.inputs["To Min"].default_value = 1.0
    rock_ramp.inputs["To Max"].default_value = 0.0
    nt.links.new(sep_n.outputs["Z"], rock_ramp.inputs["Value"])

    mix_rock = nt.nodes.new("ShaderNodeMix")
    mix_rock.data_type = "RGBA"
    mix_rock.inputs[6].default_value = color_rgba
    mix_rock.inputs[7].default_value = (0.36, 0.34, 0.30, 1.0)  # Weathered Jiangnan karst slope
    nt.links.new(rock_ramp.outputs["Result"], mix_rock.inputs["Factor"])

    mix_sb = nt.nodes.new("ShaderNodeMix")
    mix_sb.data_type = "RGBA"
    mix_sb.inputs[7].default_value = (0.48, 0.44, 0.36, 1.0)  # Pale-ochre/grey cobble streambed
    nt.links.new(img_sb.outputs["Color"], mix_sb.inputs["Factor"])
    nt.links.new(mix_rock.outputs[2], mix_sb.inputs[6])
    nt.links.new(mix_sb.outputs[2], bsdf.inputs["Base Color"])


def _wire_hypsometry(nt, bsdf, color_rgba, paving: Optional[Tuple[Path, int]]) -> None:
    """Colour Shuangjin by height. paving: its mask and the size of the grid it has to share."""
    import bpy

    # False-colour hypsometry for reading the retaining steps against the
    # foothills, not a substitute for the six runtime ground materials.
    pos = nt.nodes.new('ShaderNodeNewGeometry')
    split = nt.nodes.new('ShaderNodeSeparateXYZ')
    scale = nt.nodes.new('ShaderNodeMapRange')
    scale.inputs['From Max'].default_value = 48
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    stops = ramp.color_ramp.elements
    stops[0].color = (0.27, 0.19, 0.11, 1)
    stops[1].color = (0.075, 0.15, 0.08, 1)
    stops.new(0.12).color = color_rgba
    stops.new(0.36).color = (0.39, 0.32, 0.16, 1)
    stops.new(0.52).color = (0.54, 0.46, 0.28, 1)
    nt.links.new(pos.outputs['Position'], split.inputs[0])
    nt.links.new(split.outputs['Z'], scale.inputs[0])
    nt.links.new(scale.outputs[0], ramp.inputs[0])
    color = ramp.outputs[0]
    if paving is not None:
        mask_path, res_h = paving
        # SJ022: pale flagstone over the actual exclusion raster, not
        # a projected approximation of the old rectangular districts.
        mask = nt.nodes.new('ShaderNodeTexImage')
        mask.image = bpy.data.images.load(str(mask_path))
        mask.image.colorspace_settings.name = 'Non-Color'
        if tuple(mask.image.size) != (res_h, res_h):
            raise ValueError('Paving mask and landscape grids disagree')
        mask.interpolation = 'Closest'
        mask.extension = 'EXTEND'
        flags = nt.nodes.new('ShaderNodeMixRGB')
        flags.inputs[2].default_value = (0.55, 0.52, 0.46, 1)
        nt.links.new(mask.outputs['Color'], flags.inputs[0])
        nt.links.new(color, flags.inputs[1])
        color = flags.outputs[0]
    nt.links.new(color, bsdf.inputs['Base Color'])


def _terrain_material(obj_name: str, region: str, color_rgba, streambed_mask_path: Optional[Path], paving: Optional[Tuple[Path, int]]):
    """The preview material of a terrain patch."""
    import bpy

    t_mat = bpy.data.materials.new(f"{obj_name}Mat")
    t_mat.use_nodes = True
    nt = t_mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.90
    if streambed_mask_path is not None and streambed_mask_path.is_file():
        _wire_streambed(nt, bsdf, streambed_mask_path, color_rgba)
    elif region == 'Shuangjin':
        _wire_hypsometry(nt, bsdf, color_rgba, paving)
    else:
        bsdf.inputs["Base Color"].default_value = color_rgba
    return t_mat


def _terrain_grid(obj_name: str, step: int, res_h: int, h_vals, half_ext: float, x_bounds_m, y_bounds_m):
    """A mesh over every step-th sample of a height field, within the bounds in metres."""
    import bmesh
    import bpy
    from mathutils import Vector

    col_min = max(0, int(math.floor(x_bounds_m[0] + half_ext))) if x_bounds_m else 0
    col_max = min(res_h - 1, int(math.ceil(x_bounds_m[1] + half_ext))) if x_bounds_m else (res_h - 1)
    row_min = max(0, int(math.floor(y_bounds_m[0] + half_ext))) if y_bounds_m else 0
    row_max = min(res_h - 1, int(math.ceil(y_bounds_m[1] + half_ext))) if y_bounds_m else (res_h - 1)

    cols_list = list(range(col_min, col_max, step))
    if not cols_list or cols_list[-1] != col_max:
        cols_list.append(col_max)
    rows_list = list(range(row_min, row_max, step))
    if not rows_list or rows_list[-1] != row_max:
        rows_list.append(row_max)

    bm_t = bmesh.new()
    uv_layer = bm_t.loops.layers.uv.new("UVMap")
    verts_g = []
    for row_idx in rows_list:
        wy = -half_ext + row_idx
        vrow = []
        for col_idx in cols_list:
            wx = -half_ext + col_idx
            wz = h_vals[row_idx * res_h + col_idx]
            vrow.append(bm_t.verts.new(Vector((wx, wy, wz))))
        verts_g.append(vrow)
    inv_span = 1.0 / float(res_h - 1)
    for ry in range(len(rows_list) - 1):
        v0 = 1.0 - rows_list[ry] * inv_span
        v1 = 1.0 - rows_list[ry + 1] * inv_span
        for rx in range(len(cols_list) - 1):
            u0 = cols_list[rx] * inv_span
            u1 = cols_list[rx + 1] * inv_span
            f = bm_t.faces.new((verts_g[ry][rx], verts_g[ry][rx + 1], verts_g[ry + 1][rx + 1], verts_g[ry + 1][rx]))
            for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                loop[uv_layer].uv = uv
    t_mesh = bpy.data.meshes.new(obj_name)
    bm_t.to_mesh(t_mesh)
    bm_t.free()
    t_mesh.polygons.foreach_set("use_smooth", [True] * len(t_mesh.polygons))
    t_obj = bpy.data.objects.new(obj_name, t_mesh)
    bpy.context.collection.objects.link(t_obj)
    return t_obj


def _water_cascade_material():
    """Realistic olive-jade water with WaterMask.B whitewater cascade/riffle highlight."""
    import bpy

    w_mat = bpy.data.materials.new("WaterJadeCascadeMat")
    w_mat.use_nodes = True
    w_nt = w_mat.node_tree
    w_bsdf = w_nt.nodes["Principled BSDF"]
    w_bsdf.inputs["Roughness"].default_value = 0.08
    vcol_w = w_nt.nodes.new("ShaderNodeVertexColor")
    vcol_w.layer_name = "WaterMask"
    sep_w = w_nt.nodes.new("ShaderNodeSeparateColor")
    w_nt.links.new(vcol_w.outputs["Color"], sep_w.inputs["Color"])
    # Mix shallow olive-jade (low G) -> deep mineral jade (high G), then add whitewater foam on high B
    mix_depth = w_nt.nodes.new("ShaderNodeMix")
    mix_depth.data_type = "RGBA"
    mix_depth.inputs[6].default_value = (0.18, 0.38, 0.30, 1.0)  # Shallow cobble olive-jade
    mix_depth.inputs[7].default_value = (0.04, 0.16, 0.15, 1.0)  # Deep mineral jade
    w_nt.links.new(sep_w.outputs["Green"], mix_depth.inputs["Factor"])
    foam_ramp = w_nt.nodes.new("ShaderNodeMapRange")
    foam_ramp.inputs["From Min"].default_value = 0.65
    foam_ramp.inputs["From Max"].default_value = 1.00
    foam_ramp.inputs["To Min"].default_value = 0.0
    foam_ramp.inputs["To Max"].default_value = 0.72
    w_nt.links.new(sep_w.outputs["Blue"], foam_ramp.inputs["Value"])
    mix_foam = w_nt.nodes.new("ShaderNodeMix")
    mix_foam.data_type = "RGBA"
    mix_foam.inputs[7].default_value = (0.88, 0.94, 0.95, 1.0)
    w_nt.links.new(foam_ramp.outputs["Result"], mix_foam.inputs["Factor"])
    w_nt.links.new(mix_depth.outputs[2], mix_foam.inputs[6])
    w_nt.links.new(mix_foam.outputs[2], w_bsdf.inputs["Base Color"])
    return w_mat


def _water_mask_material():
    """Direct WaterMask RGB diagnostic shader (R=bank fade, G=point-bar depth, B=cascade/riffle)."""
    import bpy

    mask_mat = bpy.data.materials.new("WaterMaskRGBMat")
    mask_mat.use_nodes = True
    m_nt = mask_mat.node_tree
    m_nt.nodes.clear()
    m_out = m_nt.nodes.new("ShaderNodeOutputMaterial")
    m_emit = m_nt.nodes.new("ShaderNodeEmission")
    m_emit.inputs["Strength"].default_value = 1.0
    m_vcol = m_nt.nodes.new("ShaderNodeVertexColor")
    m_vcol.layer_name = "WaterMask"
    m_nt.links.new(m_vcol.outputs["Color"], m_emit.inputs["Color"])
    m_nt.links.new(m_emit.outputs["Emission"], m_out.inputs["Surface"])
    return mask_mat



class _Studio:
    """The render scene in Blender and one method per contact sheet."""

    SHEETS = {
        "ART-001": "sheet_horizon",
        "ART-002": "sheet_water",
        "ART-003": "sheet_deciduous",
        "ART-004": "sheet_pines",
        "ART-005": "sheet_bamboo",
        "ART-006": "sheet_groundcover",
        "ART-007": "sheet_rocks",
        "ART-016": "sheet_willows",
        "ART-017": "sheet_debris",
        "ART-018": "sheet_aquatic",
    }

    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.direct_blender_cli = not bool(args.tiles_dir)
        self.repo = Path(args.repo) if args.repo else Path(__file__).resolve().parents[2]
        self.tiles_dir = Path(args.tiles_dir) if args.tiles_dir else (self.repo / "Saved" / "Previews" / "DCC" / "_tiles")
        self.res = max(128, int(args.res))
        self.samples = max(8, int(args.samples))
        self.logged_backend = False

    def resolve_tex_set(self, staging_rel_d: str, fallback_artsource_rel_d: str) -> Tuple[Path, Optional[Path], Optional[Path]]:
        """Prefer restaged v0.1.3 float32 PBR textures in Staging/Textures/, falling back to ArtSource."""
        d_path = self.repo / staging_rel_d
        if not d_path.is_file():
            d_path = self.repo / fallback_artsource_rel_d
        stem = d_path.stem[:-2] if d_path.stem.endswith("_D") else d_path.stem
        n_path = d_path.with_name(f"{stem}_N.png")
        orm_path = d_path.with_name(f"{stem}_ORM.png")
        return d_path, (n_path if n_path.is_file() else None), (orm_path if orm_path.is_file() else None)

    def reset_render_scene(
        self,
        res_x: Optional[int] = None,
        res_y: Optional[int] = None,
        samples: Optional[int] = None,
        water_ground: bool = False,
    ) -> None:
        import bpy

        from common_fbx import configure_cycles_oidn

        res_x, res_y, samples = res_x or self.res, res_y or self.res, samples or self.samples
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        dev_label, den_label = configure_cycles_oidn(
            scene,
            samples=samples,
            res_x=res_x,
            res_y=res_y,
            prefer_gpu=not self.args.cpu,
        )
        if not self.logged_backend:
            print(f"[CYCLES] device={dev_label} denoiser={den_label} res={res_x}x{res_y} samples={samples}")
            self.logged_backend = True

        # Crisp alpine daylight look-dev rig matching DEC-055
        world = bpy.data.worlds.new("LookDevWorld")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.50, 0.65, 0.84, 1.0)
            bg.inputs["Strength"].default_value = 0.82

        sun_data = bpy.data.lights.new("SunKey", type="SUN")
        sun_data.energy = 4.0
        sun_data.angle = math.radians(1.5)
        sun_data.color = (1.0, 0.96, 0.89)
        sun_obj = bpy.data.objects.new("SunKey", sun_data)
        sun_obj.rotation_euler = (math.radians(46.0), math.radians(14.0), math.radians(-38.0))
        bpy.context.collection.objects.link(sun_obj)

        bpy.ops.mesh.primitive_circle_add(vertices=48, radius=32.0, fill_type="NGON", location=(0, 0, 0))
        gnd = bpy.context.active_object
        gnd.name = "PreviewGround"
        gmat = bpy.data.materials.new("PreviewGroundMat")
        gmat.use_nodes = True
        bsdf = gmat.node_tree.nodes.get("Principled BSDF")
        if water_ground:
            bsdf.inputs["Base Color"].default_value = (0.09, 0.34, 0.38, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.14
            bsdf.inputs["Alpha"].default_value = 0.68
        else:
            bsdf.inputs["Base Color"].default_value = (0.24, 0.30, 0.18, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.92
        gnd.data.materials.append(gmat)
        if self.args.silhouettes:
            gnd.hide_render = True
            scene.render.film_transparent = True
            scene.render.image_settings.color_mode = 'RGBA'
            bg.inputs['Color'].default_value = (0.68, 0.68, 0.68, 1.)
            sun_data.color = (1., 1., 1.)

    def render_views(
        self,
        obj: bpy.types.Object,
        view_specs: Sequence[Tuple[str, float, float, bool]],
        ground_z: float = 0.0,
    ) -> None:
        import bpy
        from mathutils import Vector

        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = obj.evaluated_get(depsgraph)
        corners = [eval_obj.matrix_world @ Vector(b) for b in eval_obj.bound_box]
        xs = [c.x for c in corners]
        ys = [c.y for c in corners]
        zs = [c.z for c in corners]
        center = Vector((0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))))
        span_xy = max(max(xs) - min(xs), max(ys) - min(ys), 0.2)
        span_z = max(max(zs) - min(zs), 0.2)
        radius = 0.5 * math.sqrt(span_xy * span_xy + span_z * span_z)

        gnd = bpy.data.objects.get("PreviewGround")
        if gnd:
            gnd.location.z = ground_z
            gnd.scale = (max(radius * 0.18, 0.2), max(radius * 0.18, 0.2), 1.0)

        cam_data = bpy.data.cameras.new("PreviewCam")
        cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
        bpy.context.collection.objects.link(cam_obj)
        bpy.context.scene.camera = cam_obj

        for fname, pitch_deg, yaw_deg, is_ortho in view_specs:
            p_rad = math.radians(abs(pitch_deg))
            y_rad = math.radians(yaw_deg)
            dist = radius * 3.05
            cam_dir = Vector((
                math.cos(p_rad) * math.cos(y_rad),
                math.cos(p_rad) * math.sin(y_rad),
                math.sin(p_rad),
            )).normalized()
            cam_obj.location = center + cam_dir * dist
            direction = (center - cam_obj.location).normalized()
            cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
            if is_ortho:
                cam_data.type = "ORTHO"
                cam_data.ortho_scale = max(span_xy, span_z) * 1.24
                cam_data.clip_end = 18000.0
            else:
                cam_data.type = "PERSP"
                cam_data.lens = 45.0
                cam_data.clip_end = 18000.0
            bpy.context.scene.render.filepath = str(self.tiles_dir / fname)
            bpy.ops.render.render(write_still=True)
            print(f"[TILE] {fname}")

        bpy.data.objects.remove(cam_obj, do_unlink=True)
        bpy.data.cameras.remove(cam_data)

    def turntable_specs(self, prefix: str) -> List[Tuple[str, float, float, bool]]:
        views = [(f"{prefix}_{suffix}.png", pitch, yaw, False) for suffix, pitch, yaw in TURNTABLE_VIEWS]
        if self.args.silhouettes:
            views.append((f'{prefix}_side.png', 0., -45., True))
        return views

    def build_terrain_mesh_from_h16(
        self,
        step: int,
        obj_name: str,
        color_rgba: Tuple[float, float, float, float],
        x_bounds_m: Optional[Tuple[float, float]] = None,
        y_bounds_m: Optional[Tuple[float, float]] = None,
        h16_cache: Optional[Tuple[int, List[float]]] = None,
        streambed_mask_path: Optional[Path] = None,
    ) -> bpy.types.Object:
        import bpy

        region = 'Shuangjin' if obj_name == 'Shuangjin' else 'HomeValley'
        vars_cfg = json.loads((self.repo / f'ArtSource/Terrain/{region}.vars.json').read_text(encoding='utf-8'))
        if region == 'Shuangjin' and h16_cache is None:
            import numpy as np
            source = bpy.data.images.load(str(self.repo / 'Staging/Terrain/T_Shuangjin_H16.png'))
            source.colorspace_settings.name = 'Non-Color'
            res_h = vars_cfg['landscapeResolution']
            if tuple(source.size) != (res_h,res_h) or not source.is_float:
                raise ValueError('Expected full precision Shuangjin heightfield')
            pixels = np.empty(len(source.pixels), dtype=np.float32)
            source.pixels.foreach_get(pixels)
            # Blender stores rows bottom-first. The landscape starts at north.
            raw = np.rint(pixels.reshape(res_h,res_h,-1)[::-1,:,0]*65535)
            h_vals = ((raw-vars_cfg['u16ZeroElevation'])/vars_cfg['u16UnitsPerMeter']).ravel()
        elif h16_cache is None:
            from build_water_meshes import load_h16_meters
            res_h, h_vals = load_h16_meters(self.repo / f'Staging/Terrain/T_{region}_H16.png', vars_cfg)
        else:
            res_h, h_vals = h16_cache

        half_ext = float(vars_cfg.get("landscapeHalfExtentCm", 126000.0)) / 100.0
        t_obj = _terrain_grid(obj_name, step, res_h, h_vals, half_ext, x_bounds_m, y_bounds_m)
        paving = None
        if vars_cfg.get('layoutRevision') == 20261214:
            paving = (self.repo / 'Staging/Terrain/T_Shuangjin_Mask_PavingExclude.png', res_h)
        t_obj.data.materials.append(_terrain_material(obj_name, region, color_rgba, streambed_mask_path, paving))
        return t_obj

    def render_city(self, obj, stem, terrain=False):
        import bpy
        from mathutils import Vector

        scene = bpy.context.scene
        bpy.context.view_layer.update()
        corners = [obj.matrix_world @ Vector(p) for p in obj.bound_box]
        center = sum(corners, Vector()) / 8
        radius = max((p - center).length for p in corners)
        ground = bpy.data.objects['PreviewGround']
        ground.location.z = -0.01
        ground.scale = (radius / 5,) * 3
        lens = bpy.data.cameras.new('StreetCam')
        lens.clip_end = 18000
        lens.clip_start = 0.02
        lens.angle = math.radians(65)
        camera = bpy.data.objects.new('StreetCam', lens)
        scene.collection.objects.link(camera)
        scene.camera = camera
        # Absolute eye height, not an orbit pitch scaled by the model bounds.
        distance = max(radius * 2.15, 1.9)
        eye = (center.x + distance * 0.23, center.y - distance, self.args.eye_height)
        views = [(eye, center), (center + Vector((1.4, -1.9, 1.1)) * radius, center),
                 (center + Vector((-0.5, -0.8, 2.4)) * radius, center),
                 (center + Vector((0, -3, 0)) * radius, center)]
        if terrain:
            hit, point, _, _ = obj.ray_cast((-104, -50, 150), (0, 0, -1))
            if not hit:
                raise ValueError('Missing ground below the north canal camera')
            views = [((-104, -50, point.z + self.args.eye_height), (-36, -65, 4)),
                     ((-410, 247, 230), (2, 0, 7)), ((87, 51, 54), (184, -21, 14)),
                     ((-530, 0, 6), (0, 0, 6))]
        else:
            # Show returns and underside without a ground plane occluding them.
            views[3:3] = [(center+Vector((-1.1,2,0.8))*radius,center),
                          (center+Vector((0.8,-1.1,-2))*radius,center),
                          ((center.x,center.y-radius*0.15,self.args.eye_height),
                           (center.x+radius*0.3,center.y+radius*0.65,self.args.eye_height))]
        for name, (pos, target) in zip(CITY_VIEWS if terrain else MESH_VIEWS, views, strict=True):
            ground.hide_render = name == 'underside'
            camera.location = pos
            camera.rotation_euler = (Vector(target) - camera.location).to_track_quat('-Z', 'Y').to_euler()
            if name == 'silhouette':
                lens.type = 'ORTHO'
                lens.ortho_scale = 1060 if terrain else radius * 2.2
                ground.hide_render = scene.render.film_transparent = True
                scene.render.image_settings.color_mode = 'RGBA'
            scene.render.filepath = str(self.tiles_dir / f'{stem}_{name}.png')
            bpy.ops.render.render(write_still=True)
            print(f'[TILE] {stem}_{name}.png')

    def sheet_eye_level(self) -> None:
        """One staged FBX at human scale, with an albedo for every slot."""
        self.reset_render_scene()
        obj = _import_render_mesh(self.args.eye_level, raw_ue5_space=True)
        if len(obj.material_slots) != len(self.args.albedos):
            raise ValueError('One albedo per material slot required')
        for slot, path in zip(obj.material_slots, self.args.albedos):
            material = _build_solid_material(slot.name, *self.resolve_tex_set(str(path), str(path)))
            if 'cutout' in slot.name.lower() or path.stem == 'T_Props_StreetDressing_D':
                nt = material.node_tree
                nt.links.new(nt.nodes['Image Texture'].outputs['Alpha'], nt.nodes['Principled BSDF'].inputs['Alpha'])
            slot.material = material
        self.render_city(obj, self.args.eye_level.stem)

    def sheet_city(self) -> None:
        """ART-020 Shuangjin terrain from the street and above."""
        import bpy

        self.reset_render_scene(water_ground=True)
        water = bpy.data.objects['PreviewGround'].data.materials[0].node_tree.nodes['Principled BSDF']
        water.inputs['Base Color'].default_value = (0.046, 0.22, 0.18, 1)
        water.inputs['Alpha'].default_value = 1.0
        obj = self.build_terrain_mesh_from_h16(1, 'Shuangjin', (0.57, 0.39, 0.21, 1))
        self.render_city(obj, 'ART-020', terrain=True)

    def sheet_horizon(self) -> None:
        """ART-001 & ART-008 Horizon Ridge Ring & Ridge Cloud Bank"""
        import bpy
        from mathutils import Vector

        self.reset_render_scene(self.res, self.res, samples=self.samples)
        gnd = bpy.data.objects.get("PreviewGround")
        if gnd:
            bpy.data.objects.remove(gnd, do_unlink=True)
        self.build_terrain_mesh_from_h16(8, "LandscapeRimPreview", (0.32, 0.42, 0.24, 1.0))

        ring_obj = _import_render_mesh(self.repo / "Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx")
        ring_obj.rotation_euler = (0.0, 0.0, math.radians(26.0))
        ring_obj.scale = (0.01, 0.01, 0.01 * 0.78)
        r_mat = bpy.data.materials.new("HorizonRidgeMat")
        r_mat.use_nodes = True
        r_bsdf = r_mat.node_tree.nodes["Principled BSDF"]
        r_bsdf.inputs["Base Color"].default_value = (0.36, 0.43, 0.52, 1.0)
        r_bsdf.inputs["Roughness"].default_value = 0.88
        ring_obj.data.materials.clear()
        ring_obj.data.materials.append(r_mat)

        cam_data = bpy.data.cameras.new("HorizCam")
        cam_data.clip_end = 20000.0
        cam_data.lens = 34.0
        cam_obj = bpy.data.objects.new("HorizCam", cam_data)
        bpy.context.collection.objects.link(cam_obj)
        bpy.context.scene.camera = cam_obj
        for fname, loc, target in (
            ("art001_north.png", (-450.0, -180.0, 260.0), (2600.0, 420.0, 260.0)),
            ("art001_south.png", (380.0, 120.0, 260.0), (-2900.0, -120.0, 220.0)),
            ("art001_aerial.png", (-2400.0, -2400.0, 2400.0), (400.0, 400.0, 220.0)),
        ):
            cam_obj.location = Vector(loc)
            cam_obj.rotation_euler = (Vector(target) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
            bpy.context.scene.render.filepath = str(self.tiles_dir / fname)
            bpy.ops.render.render(write_still=True)
            print(f"[TILE] {fname}")

        self.reset_render_scene(self.res, self.res, samples=self.samples)
        bg = bpy.context.scene.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.16, 0.26, 0.42, 1.0)
            bg.inputs["Strength"].default_value = 0.90
        gnd = bpy.data.objects.get("PreviewGround")
        if gnd:
            bpy.data.objects.remove(gnd, do_unlink=True)
        cloud_obj = _import_render_mesh(self.repo / "Staging/Meshes/Terrain/SM_RidgeCloudBank_01.fbx")
        cloud_obj.scale = (0.01, 0.01, 0.01)
        bpy.context.view_layer.update()
        c_mat = bpy.data.materials.new("CloudMat")
        c_mat.use_nodes = True
        c_bsdf = c_mat.node_tree.nodes["Principled BSDF"]
        c_bsdf.inputs["Base Color"].default_value = (0.96, 0.98, 1.00, 1.0)
        c_bsdf.inputs["Roughness"].default_value = 0.88
        c_bsdf.inputs["Alpha"].default_value = 0.85
        cloud_obj.data.materials.clear()
        cloud_obj.data.materials.append(c_mat)
        self.render_views(cloud_obj, [("art001_cloud_28.png", 28.0, -55.0, False)], ground_z=0.0)

    def sheet_water(self) -> None:
        """ART-002 Full-Span Meandering Water Meshes & Flared poly_smin Pool (v0.1.5 PD-01/PD-02, zero crop)"""
        import bpy
        from mathutils import Vector

        art002_w = 512 if self.res >= 512 else self.res
        art002_h = max(128, int(round(art002_w * (464.0 / 500.0))))
        self.reset_render_scene(art002_w, art002_h, samples=min(self.samples, 24))
        gnd = bpy.data.objects.get("PreviewGround")
        if gnd:
            bpy.data.objects.remove(gnd, do_unlink=True)

        vars_cfg = json.loads((self.repo / "ArtSource/Terrain/HomeValley.vars.json").read_text(encoding="utf-8"))
        from build_water_meshes import compute_stream_pivot, load_h16_meters

        h16_cache = load_h16_meters(self.repo / "Staging/Terrain/T_HomeValley_H16.png", vars_cfg)
        sb_mask_path = self.repo / "Staging/Terrain/T_HomeValley_Mask_Streambed.png"

        # Uncropped full-span [-1260, +585] m pivot matching build_water_meshes.py & assemble_home_valley.py 1:1
        cx_s, cy_s, zmin_s = compute_stream_pivot(vars_cfg)

        w_mat = _water_cascade_material()
        mask_mat = _water_mask_material()

        stream_obj = _import_render_mesh(self.repo / "Staging/Meshes/Water/SM_StreamRibbon_01.fbx", raw_ue5_space=True)
        stream_obj.rotation_euler = (0.0, 0.0, 0.0)
        stream_obj.scale = (0.01, 0.01, 0.01)
        stream_obj.location = (cx_s, cy_s, zmin_s)
        stream_obj.data.materials.clear()
        stream_obj.data.materials.append(w_mat)

        pool_cfg = vars_cfg["naturalPoolMeters"]
        pool_obj = _import_render_mesh(self.repo / "Staging/Meshes/Water/SM_NaturalPool_01.fbx", raw_ue5_space=True)
        pool_obj.rotation_euler = (0.0, 0.0, 0.0)
        pool_obj.scale = (0.01, 0.01, 0.01)
        pool_obj.location = (
            float(pool_cfg["centerX"]),
            float(pool_cfg["centerY"]),
            float(pool_cfg["waterSurfaceZ"]) - 2.0,
        )
        pool_obj.data.materials.clear()
        pool_obj.data.materials.append(w_mat)

        cam_data = bpy.data.cameras.new("WaterCam")
        cam_data.clip_end = 15000.0
        cam_data.lens = 36.0
        cam_obj = bpy.data.objects.new("WaterCam", cam_data)
        bpy.context.collection.objects.link(cam_obj)
        bpy.context.scene.camera = cam_obj

        # Render each panel over an exact 1-2 m local ROI terrain patch so shoreline tuck & point-bars are razor sharp
        art002_panels = (
            (
                "art002_springhead.png",
                (522.0, 412.0, 182.0),
                (582.0, 468.0, 140.0),
                (495.0, 625.0),
                (365.0, 525.0),
                1,
                False,
            ),
            (
                "art002_meander_mask.png",
                (35.0, -210.0, 310.0),
                (15.0, 130.0, 16.0),
                (-280.0, 380.0),
                (-40.0, 340.0),
                2,
                True,
            ),
            (
                "art002_pool_confluence.png",
                (-465.0, 35.0, 165.0),
                (-335.0, 205.0, 4.0),
                (-540.0, -160.0),
                (40.0, 380.0),
                1,
                False,
            ),
            (
                "art002_south_outflow.png",
                (-720.0, 120.0, 215.0),
                (-1065.0, 430.0, 2.0),
                (-1260.0, -640.0),
                (120.0, 660.0),
                2,
                False,
            ),
        )
        for fname, loc, target, xb, yb, t_step, use_mask_rgb in art002_panels:
            t_patch = self.build_terrain_mesh_from_h16(
                t_step,
                "TerrainROIPatch",
                (0.24, 0.34, 0.18, 1.0),
                x_bounds_m=xb,
                y_bounds_m=yb,
                h16_cache=h16_cache,
                streambed_mask_path=sb_mask_path,
            )
            active_mat = mask_mat if use_mask_rgb else w_mat
            stream_obj.data.materials[0] = active_mat
            pool_obj.data.materials[0] = active_mat
            cam_obj.location = Vector(loc)
            cam_obj.rotation_euler = (Vector(target) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
            bpy.context.scene.render.filepath = str(self.tiles_dir / fname)
            bpy.ops.render.render(write_still=True)
            print(f"[TILE] {fname}")
            bpy.data.objects.remove(t_patch, do_unlink=True)

        if self.direct_blender_cli:
            self.compose_water_sheet()

    def compose_water_sheet(self) -> None:
        """Compose the 1024x1024 sheet inside Blender, for a direct call without the Python wrapper:
        `blender --background --python render_contact_sheets.py -- --only ART-002`"""
        import bpy

        out_sheet = self.repo / "Saved" / "Previews" / "DCC" / "ART-002-fullspan-water-meshes.png"
        out_sheet.parent.mkdir(parents=True, exist_ok=True)
        sheet_img = bpy.data.images.new("ART002Sheet", width=1024, height=1024, alpha=False)
        buf = [0.09, 0.10, 0.12, 1.0] * (1024 * 1024)
        tile_files = [
            ("art002_springhead.png", 0, 1),
            ("art002_meander_mask.png", 1, 1),
            ("art002_pool_confluence.png", 0, 0),
            ("art002_south_outflow.png", 1, 0),
        ]
        for fn, col_i, row_i in tile_files:
            tp = self.tiles_dir / fn
            if not tp.is_file():
                continue
            im_b = bpy.data.images.load(str(tp), check_existing=False)
            im_b.scale(500, 500)
            px = list(im_b.pixels)
            x_off = 8 + col_i * 508
            y_off = 8 + row_i * 508
            for py in range(500):
                src_start = py * 500 * 4
                dst_start = ((y_off + py) * 1024 + x_off) * 4
                buf[dst_start : dst_start + 500 * 4] = px[src_start : src_start + 500 * 4]
            bpy.data.images.remove(im_b)
        sheet_img.pixels.foreach_set(buf)
        sheet_img.filepath_raw = str(out_sheet)
        sheet_img.file_format = "PNG"
        sheet_img.save()
        bpy.data.images.remove(sheet_img)
        print(f"[PREVIEW] Saved Saved/Previews/DCC/ART-002-fullspan-water-meshes.png (1024x1024)")

    def sheet_deciduous(self) -> None:
        """ART-003 Deciduous Trees (-28 / -45 / -58 deg + Bare Winter)"""
        leaf_set = self.resolve_tex_set(
            "Staging/Textures/Foliage/T_Leaf_Deciduous_D.png",
            "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Deciduous_D.png",
        )
        bark_set = self.resolve_tex_set(
            "Staging/Textures/Foliage/T_Bark_Deciduous_D.png",
            "ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Deciduous_D.png",
        )
        for tag, fbx_name in (
            ("d01", "SM_Tree_Deciduous_01.fbx"),
            ("d02", "SM_Tree_Deciduous_02.fbx"),
            ("d03", "SM_Tree_Deciduous_03.fbx"),
        ):
            self.reset_render_scene(self.res, self.res, samples=self.samples)
            obj = _import_render_mesh(self.repo / "Staging/Meshes/Foliage" / fbx_name)
            _assign_foliage_materials(obj, tag, leaf_set, bark_set, winter_bare=False)
            self.render_views(obj, self.turntable_specs(f"art003_{tag}"))
            _strip_leaf_cards_for_winter(obj)
            _assign_foliage_materials(obj, f"{tag}_W", leaf_set, bark_set, winter_bare=True)
            self.render_views(obj, [(f"art003_{tag}_winter.png", 28.0, -35.0, False)])

    def sheet_pines(self) -> None:
        """ART-004 Mountain Pines"""
        leaf_set = self.resolve_tex_set(
            "Staging/Textures/Foliage/T_Leaf_Pine_D.png",
            "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Pine_D.png",
        )
        bark_set = self.resolve_tex_set(
            "Staging/Textures/Foliage/T_Bark_Pine_D.png",
            "ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Pine_D.png",
        )
        for tag, fbx_name in (("p01", "SM_Tree_Pine_01.fbx"), ("p02", "SM_Tree_Pine_02.fbx")):
            self.reset_render_scene(self.res, self.res, samples=self.samples)
            obj = _import_render_mesh(self.repo / "Staging/Meshes/Foliage" / fbx_name)
            _assign_foliage_materials(obj, tag, leaf_set, bark_set)
            self.render_views(obj, self.turntable_specs(f"art004_{tag}"))

    def sheet_bamboo(self) -> None:
        """ART-005 Bamboo Groves (v0.1.4 2-slot: Slot 0 T_Bark_Bamboo Wrap + Slot 1 T_Leaf_Bamboo Clamp)"""
        bam_leaf_set = self.resolve_tex_set(
            "Staging/Textures/Foliage/T_Leaf_Bamboo_D.png",
            "Staging/Textures/Foliage/T_Leaf_Bamboo_D.png",
        )
        bam_bark_set = self.resolve_tex_set(
            "Staging/Textures/Foliage/T_Bark_Bamboo_D.png",
            "ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Bamboo_D.png",
        )
        for tag, fbx_name in (("b01", "SM_Bamboo_Grove_01.fbx"), ("b02", "SM_Bamboo_Grove_02.fbx")):
            self.reset_render_scene(self.res, self.res, samples=self.samples)
            obj = _import_render_mesh(self.repo / "Staging/Meshes/Foliage" / fbx_name)
            _assign_foliage_materials(obj, tag, bam_leaf_set, bam_bark_set)
            self.render_views(obj, self.turntable_specs(f"art005_{tag}"))

    def sheet_groundcover(self) -> None:
        """ART-006 Groundcover (Opaque 3D geometry Grass/ClearingTurf + 3D-baked Wildflowers/Reeds/Shrubs)"""
        gc_set = self.resolve_tex_set(
            "Staging/Textures/Foliage/T_Groundcover_Atlas_D.png",
            "ArtSource/Concepts_2D/Environment/Foliage/T_Groundcover_Atlas_D.png",
        )
        wf_set = self.resolve_tex_set(
            "Staging/Textures/Foliage/T_Wildflower_Atlas_D.png",
            "ArtSource/Concepts_2D/Environment/Foliage/T_Wildflower_Atlas_D.png",
        )
        for tag, fbx_name, tset, is_opaque_grass in (
            ("g01", "SM_Groundcover_Grass_01.fbx", None, True),
            ("ct01", "SM_Groundcover_ClearingTurf_01.fbx", None, True),
            ("wf01", "SM_Groundcover_Wildflower_01.fbx", wf_set, False),
            ("r01", "SM_Groundcover_Reed_01.fbx", gc_set, False),
            ("s01", "SM_Groundcover_Shrub_01.fbx", gc_set, False),
        ):
            self.reset_render_scene(self.res, self.res, samples=self.samples)
            obj = _import_render_mesh(self.repo / "Staging/Meshes/Foliage" / fbx_name)
            if is_opaque_grass:
                obj.data.materials.clear()
                obj.data.materials.append(
                    _build_opaque_grass_material(
                        f"Mat_{tag}",
                        root_rgb=(0.15, 0.25, 0.09) if tag == "g01" else (0.18, 0.28, 0.11),
                        tip_rgb=(0.38, 0.56, 0.17) if tag == "g01" else (0.34, 0.50, 0.18),
                    )
                )
            else:
                _assign_foliage_materials(obj, tag, tset, None, apply_root_ao=True)
            self.render_views(obj, self.turntable_specs(f"art006_{tag}"))

    def sheet_rocks(self) -> None:
        """ART-007 Stratified Limestone Cliffs, Boulders & Scree"""
        rock_d, rock_n, rock_orm = self.resolve_tex_set(
            "Staging/Textures/Rocks/T_Rock_Mountain_D.png",
            "ArtSource/Concepts_2D/Environment/Rocks/T_Rock_Mountain_D.png",
        )
        for tag, fbx_name in (
            ("c01", "SM_Rock_Cliff_01.fbx"),
            ("c02", "SM_Rock_Cliff_02.fbx"),
            ("b01", "SM_Rock_Boulder_01.fbx"),
            ("b02", "SM_Rock_Boulder_02.fbx"),
            ("sc01", "SM_Rock_Scree_01.fbx"),
            ("sc02", "SM_Rock_Scree_02.fbx"),
        ):
            self.reset_render_scene(self.res, self.res, samples=self.samples)
            obj = _import_render_mesh(self.repo / "Staging/Meshes/Rocks" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(_build_solid_material(f"Mat_{tag}", rock_d, rock_n, rock_orm))
            self.render_views(obj, self.turntable_specs(f"art007_{tag}"), ground_z=0.0)

    def sheet_willows(self) -> None:
        """ART-016 Riverside Weeping Willows"""
        leaf_set = self.resolve_tex_set(
            "Staging/Textures/Foliage/T_Leaf_Willow_D.png",
            "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Willow_D.png",
        )
        bark_set = self.resolve_tex_set(
            "Staging/Textures/Foliage/T_Bark_Willow_D.png",
            "ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Willow_D.png",
        )
        for tag, fbx_name in (("w01", "SM_Tree_Willow_01.fbx"), ("w02", "SM_Tree_Willow_02.fbx")):
            self.reset_render_scene(self.res, self.res, samples=self.samples)
            obj = _import_render_mesh(self.repo / "Staging/Meshes/Foliage" / fbx_name)
            _assign_foliage_materials(obj, tag, leaf_set, bark_set, winter_bare=False)
            self.render_views(obj, self.turntable_specs(f"art016_{tag}"))
            _strip_leaf_cards_for_winter(obj)
            _assign_foliage_materials(obj, f"{tag}_W", leaf_set, bark_set, winter_bare=True)
            self.render_views(obj, [(f"art016_{tag}_winter.png", 28.0, -40.0, False)])

    def sheet_debris(self) -> None:
        """ART-017 Woodland Debris & Shoreline Cobbles"""
        deb_set = self.resolve_tex_set(
            "Staging/Textures/Debris/T_Woodland_Debris_D.png",
            "ArtSource/Concepts_2D/Environment/Debris/T_Woodland_Debris_D.png",
        )
        for tag, fbx_name, is_fern in (
            ("f01", "SM_Debris_Fern_01.fbx", True),
            ("l01", "SM_Debris_FallenLog_01.fbx", False),
            ("gs01", "SM_Debris_GroundStone_01.fbx", False),
            ("cs01", "SM_Debris_CobbleScatter_01.fbx", False),
        ):
            self.reset_render_scene(self.res, self.res, samples=self.samples)
            obj = _import_render_mesh(self.repo / "Staging/Meshes/Debris" / fbx_name)
            if is_fern:
                _assign_foliage_materials(obj, tag, deb_set, None, apply_root_ao=True)
            else:
                obj.data.materials.clear()
                obj.data.materials.append(_build_solid_material(f"Mat_{tag}", deb_set[0], deb_set[1], deb_set[2], roughness=0.80))
            self.render_views(obj, self.turntable_specs(f"art017_{tag}"), ground_z=0.0)

    def sheet_aquatic(self) -> None:
        """ART-018 Calm-Pool Aquatic Flora"""
        aq_set = self.resolve_tex_set(
            "Staging/Textures/Aquatic/T_Aquatic_Flora_D.png",
            "ArtSource/Concepts_2D/Environment/Aquatic/T_Aquatic_Flora_D.png",
        )
        for tag, fbx_name in (("wl01", "SM_Aquatic_WaterLily_01.fbx"), ("sr01", "SM_Aquatic_SubmergedRush_01.fbx")):
            self.reset_render_scene(self.res, self.res, samples=self.samples, water_ground=True)
            obj = _import_render_mesh(self.repo / "Staging/Meshes/Aquatic" / fbx_name)
            _assign_foliage_materials(obj, tag, aq_set, None, apply_root_ao=False)
            self.render_views(obj, self.turntable_specs(f"art018_{tag}"), ground_z=0.0)


def _run_blender() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default="")
    parser.add_argument("--tiles-dir", default="")
    parser.add_argument("--silhouettes", action="store_true", help="Neutral, transparent Cycles tiles for Phase E crown measurements")
    parser.add_argument("--only", default="")
    parser.add_argument("--res", type=int, default=1024)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--cpu", action="store_true")
    _city_options(parser)
    parser.add_argument('-NoProfile', '-NonInteractive', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    studio = _Studio(args)
    studio.tiles_dir.mkdir(parents=True, exist_ok=True)
    if args.eye_level:
        studio.sheet_eye_level()
        return 0
    only_set = {tok.strip().upper() for tok in args.only.split(",") if tok.strip()}
    if 'ART-020' in only_set:
        studio.sheet_city()
    for sheet_id, method in studio.SHEETS.items():
        if not only_set or sheet_id in only_set:
            getattr(studio, method)()
    return 0


if __name__ == "__main__":
    if _is_inside_blender():
        raise SystemExit(_run_blender())
    raise SystemExit(_run_wrapper())
