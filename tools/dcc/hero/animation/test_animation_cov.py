"""Self-contained, zero-LFS behavioral test suite for tools/dcc/hero/animation/.

Exercises all 12 pure-Python animation modules (rig, bvh, retarget, arms, body,
engine, preview, recipes, loops, moves, check, build_clips) exclusively on
synthetic fixtures inside temporary directories.
"""
from __future__ import annotations

import contextlib
from dataclasses import replace
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import arms  # noqa: E402
import body  # noqa: E402
import build_clips  # noqa: E402
import bvh  # noqa: E402
import check  # noqa: E402
import engine  # noqa: E402
import loops  # noqa: E402
import moves  # noqa: E402
import preview  # noqa: E402
import recipes  # noqa: E402
import retarget  # noqa: E402
import rig as rig_mod  # noqa: E402


# ---------------------------------------------------------------------------
# Synthetic 89-joint rig, skinned mesh, and BVH capture fixtures
# ---------------------------------------------------------------------------

def _char_to_blender(pos_cm: tuple[float, float, float]) -> list[list[float]]:
    """Build a 4x4 Blender bind matrix whose char-space head is `pos_cm` and rest is I."""
    cx, cy, cz = pos_cm
    m = np.eye(4)
    m[:3, :3] = rig_mod.FROM_BLENDER.T
    m[:3, 3] = np.array([cy, -cx, cz], float) / 100.0
    return m.tolist()


def _synthetic_rig_rows() -> list[dict]:
    """Return an 89-joint Hua-Yan-proportioned skeleton with parents before children."""
    spec: list[tuple[str, str | None, tuple[float, float, float]]] = [
        ("root", None, (0.0, 0.0, 0.0)),
        ("pelvis", "root", (0.0, 0.0, 89.0)),
        ("spine_01", "pelvis", (0.0, 0.0, 96.0)),
        ("spine_02", "spine_01", (0.0, 0.0, 104.0)),
        ("spine_03", "spine_02", (0.0, 0.0, 112.0)),
        ("spine_04", "spine_03", (0.0, 0.0, 121.0)),
        ("spine_05", "spine_04", (0.0, 0.0, 129.0)),
        ("neck_01", "spine_05", (0.0, 0.0, 136.0)),
        ("neck_02", "neck_01", (0.0, 0.0, 141.0)),
        ("head", "neck_02", (0.0, 0.0, 148.0)),
    ]
    for s, sign in (("l", 1.0), ("r", -1.0)):
        spec += [
            (f"clavicle_{s}", "spine_05", (0.0, sign * 4.0, 131.0)),
            (f"upperarm_{s}", f"clavicle_{s}", (0.0, sign * 14.0, 130.0)),
            (f"upperarm_twist_01_{s}", f"upperarm_{s}", (0.0, sign * 19.0, 122.0)),
            (f"upperarm_twist_02_{s}", f"upperarm_{s}", (0.0, sign * 24.0, 114.0)),
            (f"lowerarm_{s}", f"upperarm_{s}", (-1.0, sign * 29.0, 106.0)),
            (f"lowerarm_twist_01_{s}", f"lowerarm_{s}", (0.0, sign * 34.0, 98.0)),
            (f"lowerarm_twist_02_{s}", f"lowerarm_{s}", (0.0, sign * 39.0, 90.0)),
            (f"hand_{s}", f"lowerarm_{s}", (0.0, sign * 44.0, 82.0)),
            (f"thumb_01_{s}", f"hand_{s}", (2.5, sign * 46.0, 80.0)),
            (f"thumb_02_{s}", f"thumb_01_{s}", (4.0, sign * 47.0, 78.0)),
            (f"thumb_03_{s}", f"thumb_02_{s}", (5.5, sign * 48.0, 76.0)),
        ]
        for idx, finger in enumerate(("index", "middle", "ring", "pinky")):
            fx = 2.0 - idx * 1.3
            spec += [
                (f"{finger}_metacarpal_{s}", f"hand_{s}", (fx, sign * 46.0, 79.0)),
                (f"{finger}_01_{s}", f"{finger}_metacarpal_{s}", (fx, sign * 48.0, 76.0)),
                (f"{finger}_02_{s}", f"{finger}_01_{s}", (fx, sign * 49.5, 73.0)),
                (f"{finger}_03_{s}", f"{finger}_02_{s}", (fx, sign * 50.5, 70.5)),
            ]
        spec += [
            (f"thigh_{s}", "pelvis", (0.0, sign * 9.0, 91.0)),
            (f"thigh_twist_01_{s}", f"thigh_{s}", (1.0 / 3.0, sign * 9.0, 77.0)),
            (f"thigh_twist_02_{s}", f"thigh_{s}", (2.0 / 3.0, sign * 9.0, 63.0)),
            (f"calf_{s}", f"thigh_{s}", (1.0, sign * 9.0, 49.0)),
            (f"calf_twist_01_{s}", f"calf_{s}", (2.0 / 3.0, sign * 9.0, 34.6667)),
            (f"calf_twist_02_{s}", f"calf_{s}", (1.0 / 3.0, sign * 9.0, 20.3333)),
            (f"foot_{s}", f"calf_{s}", (0.0, sign * 9.0, 6.0)),
            (f"ball_{s}", f"foot_{s}", (12.0, sign * 9.5, 2.2)),
        ]
    spec += [
        ("ik_foot_root", "root", (0.0, 0.0, 0.0)),
        ("ik_foot_l", "ik_foot_root", (0.0, 9.0, 6.0)),
        ("ik_foot_r", "ik_foot_root", (0.0, -9.0, 6.0)),
        ("ik_hand_root", "root", (0.0, 0.0, 82.0)),
        ("ik_hand_gun", "ik_hand_root", (0.0, -44.0, 82.0)),
        ("ik_hand_l", "ik_hand_gun", (0.0, 44.0, 82.0)),
        ("ik_hand_r", "ik_hand_gun", (0.0, -44.0, 82.0)),
        ("clavicle_out_l", "spine_05", (0.0, 8.0, 131.0)),
        ("clavicle_out_r", "spine_05", (0.0, -8.0, 131.0)),
    ]
    return [{"name": n, "parent": p, "m": _char_to_blender(pos)} for n, p, pos in spec]


def _box_mesh(lo: tuple[float, float, float], hi: tuple[float, float, float]) -> tuple[np.ndarray, np.ndarray]:
    """Closed axis-aligned box with outward-facing triangles."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    verts = np.array([
        [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
        [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
    ], float)
    tris = np.array([
        [0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7],
        [0, 1, 5], [0, 5, 4], [2, 3, 7], [2, 7, 6],
        [1, 2, 6], [1, 6, 5], [3, 0, 4], [3, 4, 7],
    ], np.int32)
    return verts, tris


def _write_synthetic_mesh(path: Path, rig: rig_mod.Rig) -> None:
    """Create a compact skinned mesh.npz covering trunk, hair, sandals, bands, forearms and hands."""
    verts_list, tris_list, j_list, w_list, c_list, m_list = [], [], [], [], [], []
    base = 0

    def add_part(v_char: np.ndarray, tris: np.ndarray, joint_name: str, rgb: tuple[float, float, float], mat: int) -> None:
        nonlocal base
        n = len(v_char)
        verts_list.append(v_char)
        tris_list.append(tris + base)
        j = np.zeros((n, 4), np.int32)
        j[:, 0] = rig.index[joint_name]
        w = np.zeros((n, 4), np.float32)
        w[:, 0] = 1.0
        j_list.append(j)
        w_list.append(w)
        c_list.append(np.tile(np.array(rgb, np.float32), (n, 1)))
        m_list.append(np.full(n, mat, np.int32))
        base += n

    # Trunk (pelvis + upper chest) and hair behind head
    v_pelv, t_pelv = _box_mesh((-4.5, -6.5, 85.0), (4.5, 6.5, 95.0))
    add_part(v_pelv, t_pelv, "pelvis", (0.45, 0.35, 0.30), 0)
    v_chest, t_chest = _box_mesh((-4.0, -6.5, 119.0), (4.0, 6.5, 128.0))
    add_part(v_chest, t_chest, "spine_05", (0.50, 0.35, 0.30), 0)
    v_hair, t_hair = _box_mesh((-9.0, -4.0, 127.0), (-4.0, 4.0, 134.0))
    add_part(v_hair, t_hair, "head", (0.12, 0.12, 0.15), 1)

    for s, sign in (("l", 1.0), ("r", -1.0)):
        # Sandal sole & ankle box: z=0.2 (<1.4) for soles(), z<30 for ankle_stretch()
        y_lo, y_hi = (7.0, 12.0) if sign > 0 else (-12.0, -7.0)
        v_foot, t_foot = _box_mesh((-4.0, y_lo, 0.2), (17.5, y_hi, 3.5))
        add_part(v_foot, t_foot, f"foot_{s}", (0.30, 0.22, 0.18), 2)

        # Armlet band along upperarm (14..20.5 cm from shoulder toward elbow)
        sh = rig.head[rig.index[f"upperarm_{s}"]]
        el = rig.head[rig.index[f"lowerarm_{s}"]]
        along = rig_mod.unit(el - sh)
        p0, p1 = sh + along * 16.0, sh + along * 19.0
        v_band = np.array([
            p0 + [1.5, 0.0, 0.0], p0 + [-1.5, 0.0, 0.0], p0 + [0.0, sign * 1.5, 0.0],
            p1 + [1.5, 0.0, 0.0], p1 + [-1.5, 0.0, 0.0], p1 + [0.0, sign * 1.5, 0.0],
        ], float)
        t_band = np.array([[0, 1, 3], [1, 4, 3], [1, 2, 4], [2, 5, 4]], np.int32)
        add_part(v_band, t_band, f"upperarm_{s}", (0.75, 0.65, 0.45), 3)

        # Forearm (>= 6 vertices so [::3] yields >= 2 points)
        ha = rig.head[rig.index[f"hand_{s}"]]
        mid = 0.5 * (el + ha)
        v_fore, t_fore = _box_mesh((mid[0] - 1.5, mid[1] - 1.5, mid[2] - 1.5), (mid[0] + 1.5, mid[1] + 1.5, mid[2] + 1.5))
        add_part(v_fore, t_fore, f"lowerarm_{s}", (0.80, 0.68, 0.58), 4)

        # Hand (>= 10 vertices so [::5] yields >= 2 points)
        v_hand, t_hand = _box_mesh((ha[0] - 1.5, ha[1] - 1.5, ha[2] - 1.5), (ha[0] + 1.5, ha[1] + 1.5, ha[2] + 1.5))
        v_hand = np.vstack([v_hand, ha + [0.0, 0.0, -2.5], ha + [1.5, 0.0, -2.5]])
        t_hand = np.vstack([t_hand, [[0, 8, 9]]])
        add_part(v_hand, t_hand, f"hand_{s}", (0.82, 0.70, 0.60), 4)

    v_all = np.vstack(verts_list)
    v_blender = (v_all @ rig_mod.FROM_BLENDER / 100.0).astype(np.float32)
    np.savez(
        path,
        names=np.array(rig.names),
        **{
            "BodyClean|v": v_blender,
            "BodyClean|t": np.vstack(tris_list).astype(np.int32),
            "BodyClean|J": np.vstack(j_list).astype(np.int32),
            "BodyClean|W": np.vstack(w_list).astype(np.float32),
            "BodyClean|c": np.vstack(c_list).astype(np.float32),
            "BodyClean|m": np.concatenate(m_list).astype(np.int32),
        },
    )


_BVH_HEADER = """HIERARCHY
ROOT Hips
{
  OFFSET 0.0 90.0 0.0
  CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation
  JOINT Spine1
  {
    OFFSET 0.0 26.0 0.0
    CHANNELS 3 Zrotation Xrotation Yrotation
    JOINT Neck
    {
      OFFSET 0.0 19.0 0.0
      CHANNELS 3 Zrotation Xrotation Yrotation
      JOINT Head
      {
        OFFSET 0.0 12.0 0.0
        CHANNELS 3 Zrotation Xrotation Yrotation
        End Site
        {
          OFFSET 0.0 10.0 0.0
        }
      }
    }
    JOINT LeftShoulder
    {
      OFFSET 5.0 15.0 0.0
      CHANNELS 3 Zrotation Xrotation Yrotation
      JOINT LeftArm
      {
        OFFSET 10.0 0.0 0.0
        CHANNELS 3 Zrotation Xrotation Yrotation
        JOINT LeftForeArm
        {
          OFFSET 15.0 -22.0 0.0
          CHANNELS 3 Zrotation Xrotation Yrotation
          JOINT LeftHand
          {
            OFFSET 15.0 -22.0 0.0
            CHANNELS 3 Zrotation Xrotation Yrotation
            End Site
            {
              OFFSET 5.0 -6.0 0.0
            }
          }
        }
      }
    }
    JOINT RightShoulder
    {
      OFFSET -5.0 15.0 0.0
      CHANNELS 3 Zrotation Xrotation Yrotation
      JOINT RightArm
      {
        OFFSET -10.0 0.0 0.0
        CHANNELS 3 Zrotation Xrotation Yrotation
        JOINT RightForeArm
        {
          OFFSET -15.0 -22.0 0.0
          CHANNELS 3 Zrotation Xrotation Yrotation
          JOINT RightHand
          {
            OFFSET -15.0 -22.0 0.0
            CHANNELS 3 Zrotation Xrotation Yrotation
            End Site
            {
              OFFSET -5.0 -6.0 0.0
            }
          }
        }
      }
    }
  }
  JOINT LeftUpLeg
  {
    OFFSET 9.0 0.0 0.0
    CHANNELS 3 Zrotation Xrotation Yrotation
    JOINT LeftLeg
    {
      OFFSET 0.0 -42.0 0.0
      CHANNELS 3 Zrotation Xrotation Yrotation
      JOINT LeftFoot
      {
        OFFSET 0.0 -41.0 0.0
        CHANNELS 3 Zrotation Xrotation Yrotation
        JOINT LeftToeBase
        {
          OFFSET 0.0 -5.0 12.0
          CHANNELS 3 Zrotation Xrotation Yrotation
          End Site
          {
            OFFSET 0.0 0.0 6.0
          }
        }
      }
    }
  }
  JOINT RightUpLeg
  {
    OFFSET -9.0 0.0 0.0
    CHANNELS 3 Zrotation Xrotation Yrotation
    JOINT RightLeg
    {
      OFFSET 0.0 -42.0 0.0
      CHANNELS 3 Zrotation Xrotation Yrotation
      JOINT RightFoot
      {
        OFFSET 0.0 -41.0 0.0
        CHANNELS 3 Zrotation Xrotation Yrotation
        JOINT RightToeBase
        {
          OFFSET 0.0 -5.0 12.0
          CHANNELS 3 Zrotation Xrotation Yrotation
          End Site
          {
            OFFSET 0.0 0.0 6.0
          }
        }
      }
    }
  }
}
"""


def _write_synthetic_bvh(
    path: Path,
    fps: float,
    frames: int,
    speed: float = 0.0,
    stride_hz: float = 0.0,
    bob: float = 0.0,
    thigh_amp: float = 0.0,
    knee_amp: float = 0.0,
    base_knee: float = 8.0,
    turn_rate: float = 0.0,
) -> None:
    """Write a physically consistent 20-joint ASCII BVH motion file."""
    t = np.arange(frames, dtype=float) / fps
    # 6 root channels + 19 * 3 joint rotation channels = 63 columns
    data = np.zeros((frames, 63), float)
    w = 2.0 * np.pi * stride_hz * t
    data[:, 0] = 2.0 * np.sin(w) if stride_hz else 0.4 * np.sin(0.8 * t)
    data[:, 1] = 90.0 + bob * np.cos(2.0 * w)
    data[:, 2] = speed * t
    data[:, 5] = turn_rate * t
    # Spine1 (cols 6..8): counter-twist & slight side roll
    data[:, 6] = 2.5 * np.sin(w)
    data[:, 8] = 6.0 * np.sin(w)
    # Arms: LeftArm (18..20), LeftForeArm (21..23), RightArm (30..32), RightForeArm (33..35)
    data[:, 19] = 15.0 * np.sin(w)
    data[:, 22] = -20.0
    data[:, 31] = -15.0 * np.sin(w)
    data[:, 34] = -20.0
    # Left leg: LeftUpLeg (39..41), LeftLeg (42..44), LeftFoot (45..47)
    data[:, 40] = -thigh_amp * np.sin(w) - 4.0
    data[:, 43] = base_knee + knee_amp * (0.5 - 0.5 * np.cos(w))
    data[:, 46] = 10.0 * np.cos(w)
    # Right leg: RightUpLeg (51..53), RightLeg (54..56), RightFoot (57..59)
    data[:, 52] = thigh_amp * np.sin(w) - 4.0
    data[:, 55] = base_knee + knee_amp * (0.5 + 0.5 * np.cos(w))
    data[:, 58] = -10.0 * np.cos(w)

    lines = [_BVH_HEADER, "MOTION\n", f"Frames: {frames}\n", f"Frame Time: {1.0 / fps:.8f}\n"]
    lines.extend(" ".join(f"{v:.4f}" for v in row) + "\n" for row in data)
    path.write_text("".join(lines), encoding="ascii")


def _populate_bvh_source(src: Path) -> None:
    """Create all synthetic BVH takes required by recipes and moves inside `src`."""
    src.mkdir(parents=True, exist_ok=True)
    for cal_name in set(recipes.CALIBRATION.values()):
        _write_synthetic_bvh(src / f"{cal_name}.bvh", fps=30.0, frames=4, base_knee=8.0)

    _write_synthetic_bvh(
        src / "Male2_B3_Walk.bvh", fps=30.0, frames=56, speed=145.0, stride_hz=0.97, bob=2.2, thigh_amp=26.0, knee_amp=45.0
    )
    _write_synthetic_bvh(
        src / "Male2_C3_Run.bvh", fps=15.0, frames=18, speed=380.0, stride_hz=1.3, bob=3.5, thigh_amp=34.0, knee_amp=65.0
    )
    _write_synthetic_bvh(
        src / "Female1_C03_Run.bvh", fps=15.0, frames=18, speed=520.0, stride_hz=1.3, bob=4.0, thigh_amp=38.0, knee_amp=75.0
    )
    _write_synthetic_bvh(
        src / "Male2_A2_Sway.bvh", fps=8.0, frames=24, speed=0.0, stride_hz=0.0, bob=0.4, base_knee=10.0
    )
    _write_synthetic_bvh(
        src / "Male2_C2_RunToStand.bvh", fps=30.0, frames=65, speed=180.0, stride_hz=1.1, bob=3.0, thigh_amp=25.0, knee_amp=50.0
    )
    _write_synthetic_bvh(
        src / "Male2_C1_StandToRun.bvh", fps=30.0, frames=85, speed=220.0, stride_hz=1.1, bob=2.8, thigh_amp=28.0, knee_amp=55.0
    )
    _write_synthetic_bvh(
        src / "Male1_C01_StandToRun.bvh", fps=30.0, frames=76, speed=240.0, stride_hz=1.1, bob=2.8, thigh_amp=30.0, knee_amp=55.0
    )
    _write_synthetic_bvh(
        src / "Male2_C16_RunTurnAround.bvh",
        fps=30.0, frames=70, speed=200.0, stride_hz=1.1, bob=3.0, thigh_amp=28.0, knee_amp=55.0, turn_rate=40.0,
    )
    _write_synthetic_bvh(
        src / "Male2_C19_RunToJumpToWalk.bvh",
        fps=30.0, frames=24, speed=260.0, stride_hz=1.2, bob=5.0, thigh_amp=30.0, knee_amp=60.0,
    )


class _InlineFuture:
    def __init__(self, value):
        self._value = value

    def result(self):
        return self._value


class _InlinePool:
    """In-process replacement for ProcessPoolExecutor so CLI tests run fast and under coverage."""

    def __init__(self, _max_workers, initializer=None, initargs=()):
        if initializer is not None:
            initializer(*initargs)

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def submit(self, fn, *args, **kwargs):
        return _InlineFuture(fn(*args, **kwargs))


_SHARED_TMP: tempfile.TemporaryDirectory | None = None
_SHARED_ROOT: Path | None = None
_SHARED_RIG: rig_mod.Rig | None = None
_SHARED_BODY: preview.Body | None = None
_SHARED_SOLES: dict | None = None


def setUpModule() -> None:
    global _SHARED_TMP, _SHARED_ROOT, _SHARED_RIG, _SHARED_BODY, _SHARED_SOLES
    _SHARED_TMP = tempfile.TemporaryDirectory()
    _SHARED_ROOT = Path(_SHARED_TMP.name)
    rig_path = _SHARED_ROOT / "rig.json"
    rig_path.write_text(json.dumps(_synthetic_rig_rows()), encoding="utf8")
    _SHARED_RIG = rig_mod.Rig(rig_path)
    mesh_path = _SHARED_ROOT / "mesh.npz"
    _write_synthetic_mesh(mesh_path, _SHARED_RIG)
    _SHARED_BODY = preview.Body(mesh_path, _SHARED_RIG, spacing_cm=0.55)
    _SHARED_SOLES = engine.soles(_SHARED_RIG, _SHARED_BODY.v)


def tearDownModule() -> None:
    global _SHARED_TMP, _SHARED_ROOT, _SHARED_RIG, _SHARED_BODY, _SHARED_SOLES
    if _SHARED_TMP is not None:
        _SHARED_TMP.cleanup()
    _SHARED_TMP = _SHARED_ROOT = _SHARED_RIG = _SHARED_BODY = _SHARED_SOLES = None


# ---------------------------------------------------------------------------
# 1. rig.py tests
# ---------------------------------------------------------------------------

class TestRigMathAndHierarchy(unittest.TestCase):
    def setUp(self):
        self.rig = _SHARED_RIG

    def test_unit_about_between_log_exp_blend_twist(self):
        # unit handles non-zero and zero vectors without NaN
        u = rig_mod.unit(np.array([[3.0, 4.0, 0.0], [0.0, 0.0, 0.0]]))
        np.testing.assert_allclose(u[0], [0.6, 0.8, 0.0], atol=1e-7)
        np.testing.assert_allclose(u[1], [0.0, 0.0, 0.0], atol=1e-7)

        # about produces orthogonal rotation matrices matching exact 90 deg rotation
        rz = rig_mod.about([0.0, 0.0, 1.0], 90.0)
        np.testing.assert_allclose(rz @ [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], atol=1e-7)
        np.testing.assert_allclose(rz.T @ rz, np.eye(3), atol=1e-7)

        # between aligns orthogonal and parallel directions (safe fallback when s <= 1e-9)
        r_orth = rig_mod.between(np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]))
        np.testing.assert_allclose(r_orth @ [1.0, 0.0, 0.0], [0.0, 0.0, 1.0], atol=1e-7)
        r_same = rig_mod.between(np.array([0.0, 1.0, 0.0]), np.array([0.0, 1.0, 0.0]))
        np.testing.assert_allclose(r_same, np.eye(3), atol=1e-7)

        # log / exp round-trip for small (~0) and large angles
        rots = rig_mod.about([1.0, 2.0, -1.0], np.array([0.0, 1e-8, 45.0, 135.0]))
        rebuilt = rig_mod.exp(rig_mod.log(rots))
        np.testing.assert_allclose(rebuilt, rots, atol=1e-6)

        # blend interpolates smoothly along shortest arc
        a = rig_mod.about([0.0, 0.0, 1.0], 0.0)
        b = rig_mod.about([0.0, 0.0, 1.0], 80.0)
        mid = rig_mod.blend(a, b, 0.5)
        np.testing.assert_allclose(mid, rig_mod.about([0.0, 0.0, 1.0], 40.0), atol=1e-6)

        # twist recovers exact signed angle for pure twist, zero rotation, and swing*twist
        axis = np.array([0.0, 0.0, 1.0])
        np.testing.assert_allclose(rig_mod.twist(rig_mod.about(axis, -37.5), axis), -37.5, atol=1e-6)
        np.testing.assert_allclose(rig_mod.twist(np.eye(3), axis), 0.0, atol=1e-6)
        swing_twist = rig_mod.about([1.0, 0.0, 0.0], 25.0) @ rig_mod.about(axis, 42.0)
        self.assertAlmostEqual(float(rig_mod.twist(swing_twist, axis)), 42.0, places=3)

    def test_rig_forward_mirrored_and_follow(self):
        r = self.rig
        self.assertEqual(len(r.names), 89)
        self.assertAlmostEqual(r.span("thigh_l", "calf_l"), r.leg["l"][0], places=6)
        np.testing.assert_allclose(r.offset("pelvis", "spine_01"), [0.0, 0.0, 7.0], atol=1e-5)

        turn = np.broadcast_to(np.eye(3), (3, len(r.names), 3, 3)).copy()
        turn[:, r.index["thigh_l"]] = rig_mod.about([0.0, 1.0, 0.0], -30.0)
        pelvis = np.array([[0.0, 0.0, 89.0], [5.0, 0.0, 85.0], [10.0, 2.0, 88.0]])
        at = r.forward(turn, pelvis)
        # Bone length is invariant under any rotation
        calf_len = np.linalg.norm(at[:, r.index["calf_l"]] - at[:, r.index["thigh_l"]], axis=1)
        np.testing.assert_allclose(calf_len, r.leg["l"][0], atol=1e-5)
        # Root stays at bind origin even as pelvis moves
        np.testing.assert_allclose(at[:, r.index["root"]], 0.0, atol=1e-7)

        # mirrored swaps left/right and is an involution (exercises _swap creation and cache)
        mir = r.mirrored(turn)
        np.testing.assert_allclose(mir[:, r.index["thigh_r"]], rig_mod.FLIP @ turn[:, r.index["thigh_l"]] @ rig_mod.FLIP, atol=1e-7)
        np.testing.assert_allclose(r.mirrored(mir), turn, atol=1e-7)

        # follow copies parent rotation down the chain
        turn[:, r.index["hand_l"]] = rig_mod.about([1.0, 0.0, 0.0], 25.0)
        r.follow(turn, "index_metacarpal_l")
        np.testing.assert_allclose(turn[:, r.index["index_03_l"]], turn[:, r.index["hand_l"]], atol=1e-7)


# ---------------------------------------------------------------------------
# 2. bvh.py and retarget.py tests
# ---------------------------------------------------------------------------

class TestBvhAndRetarget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = _SHARED_ROOT
        cls.rig = _SHARED_RIG
        cls.cal_path = cls.root / "cal.bvh"
        cls.walk_path = cls.root / "walk.bvh"
        _write_synthetic_bvh(cls.cal_path, fps=30.0, frames=4, base_knee=10.0)
        _write_synthetic_bvh(cls.walk_path, fps=30.0, frames=16, speed=150.0, stride_hz=1.0, bob=2.0, thigh_amp=25.0, knee_amp=40.0)

    def test_bvh_load_roundtrip_and_axis_rotations(self):
        # Verify axis_rotation orthogonality and handedness for X, Y, Z
        rx = bvh.axis_rotation("X", np.array([90.0]))[0]
        ry = bvh.axis_rotation("Y", np.array([90.0]))[0]
        rz = bvh.axis_rotation("Z", np.array([90.0]))[0]
        np.testing.assert_allclose(rx @ [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], atol=1e-7)
        np.testing.assert_allclose(ry @ [0.0, 0.0, 1.0], [1.0, 0.0, 0.0], atol=1e-7)
        np.testing.assert_allclose(rz @ [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], atol=1e-7)

        mot = bvh.load(self.walk_path)
        self.assertAlmostEqual(mot.fps, 30.0, places=3)
        self.assertEqual(mot.position.shape[0], 16)
        self.assertIn("end_1", mot.names)
        # Forward motion along +Z in BVH maps to +X after STAND
        travel = mot.at("Hips")[-1] - mot.at("Hips")[0]
        self.assertGreater(travel[0], 60.0)
        self.assertAlmostEqual(travel[2], 0.0, delta=5.0)
        # Limb offset length preserved at every frame
        leg_vec = mot.at("LeftFoot") - mot.at("LeftLeg")
        np.testing.assert_allclose(np.linalg.norm(leg_vec, axis=1), 41.0, atol=1e-4)

    def test_bvh_validation_errors(self):
        # File size guard
        with mock.patch.object(bvh, "MAX_BYTES", 32):
            with self.assertRaisesRegex(ValueError, "larger than expected"):
                bvh.load(self.cal_path)

        # Unexpected '{' without pending joint
        with self.assertRaisesRegex(ValueError, "Unexpected BVH block"):
            bvh.hierarchy(["{", "MOTION"], 0)

        # Too many joints guard
        with mock.patch.object(bvh, "MAX_JOINTS", 1):
            with self.assertRaisesRegex(ValueError, "Unexpected BVH block"):
                bvh.load(self.cal_path)

        # Unknown keyword in hierarchy
        with self.assertRaisesRegex(ValueError, "Unexpected BVH word"):
            bvh.hierarchy(["BOGUS", "MOTION"], 0)

        # Broken motion block: wrong channel count and NaN entry
        bad_cols = self.root / "bad_cols.bvh"
        bad_cols.write_text(
            "HIERARCHY\nROOT Hips\n{\n OFFSET 0 0 0\n CHANNELS 3 Xposition Yposition Zposition\n}\n"
            "MOTION\nFrames: 1\nFrame Time: 0.033\n1.0 2.0\n",
            encoding="ascii",
        )
        with self.assertRaisesRegex(ValueError, "broken motion block"):
            bvh.load(bad_cols)

        bad_nan = self.root / "bad_nan.bvh"
        bad_nan.write_text(
            "HIERARCHY\nROOT Hips\n{\n OFFSET 0 0 0\n CHANNELS 3 Xposition Yposition Zposition\n}\n"
            "MOTION\nFrames: 1\nFrame Time: 0.033\n1.0 nan 3.0\n",
            encoding="ascii",
        )
        with self.assertRaisesRegex(ValueError, "broken motion block"):
            bvh.load(bad_nan)

    def test_retarget_stand_spread_straight_legs_and_lean(self):
        cal = bvh.load(self.cal_path)
        src = bvh.load(self.walk_path)

        heading = retarget.facing(cal)
        np.testing.assert_allclose(heading[0], [1.0, 0.0, 0.0], atol=1e-5)

        take_auto = retarget.retarget(self.rig, src, cal)
        take_along = retarget.retarget(self.rig, src, cal, along=[1.0, 0.0, 0.0])
        self.assertGreater(take_auto.scale, 0.5)
        self.assertEqual(take_auto.turn.shape, (16, 89, 3, 3))
        np.testing.assert_allclose(take_auto.pelvis[:, 2], take_along.pelvis[:, 2], atol=1e-4)
        self.assertIn("thigh_l", take_auto.stand)
        self.assertIn("l", take_auto.pitch)

        # straight_legs removes calibration knee bend without mutating source take
        orig_calf = take_auto.turn[:, self.rig.index["calf_l"]].copy()
        straight = retarget.straight_legs(self.rig, take_auto)
        np.testing.assert_allclose(take_auto.turn[:, self.rig.index["calf_l"]], orig_calf)
        self.assertFalse(np.allclose(straight.turn[:, self.rig.index["calf_l"]], orig_calf))

        # lean measures 0 deg upright and positive deg when pitched forward
        id_turn = np.broadcast_to(np.eye(3), (4, 89, 3, 3)).copy()
        np.testing.assert_allclose(retarget.lean(self.rig, id_turn), 0.0, atol=1e-5)
        body.tilt(self.rig, id_turn, 0.0, 15.0)
        self.assertTrue((retarget.lean(self.rig, id_turn) > 5.0).all())


# ---------------------------------------------------------------------------
# 3. arms.py and body.py tests
# ---------------------------------------------------------------------------

class TestArmsAndBody(unittest.TestCase):
    def setUp(self):
        self.rig = _SHARED_RIG

    def test_arms_swing_mix_detour_and_pose(self):
        phase = np.linspace(0.0, 1.0, 17)
        c_walk = arms.swing(recipes.WALK_ARMS, phase)
        c_sprint = arms.swing(recipes.SPRINT_ARMS, phase)
        self.assertEqual(c_walk.shape, (17, 2, arms.WIDTH))
        # Periodic closure of arm swing over [0, 1]
        np.testing.assert_allclose(c_walk[0], c_walk[-1], atol=1e-7)

        blended = arms.mix(c_walk, (c_sprint, np.linspace(0.0, 1.0, 17)))
        np.testing.assert_allclose(blended[0], c_walk[0], atol=1e-7)
        np.testing.assert_allclose(blended[-1], c_sprint[-1], atol=1e-7)

        # make_room opens hanging hands and leaves tightly bent arms mostly untouched
        room = arms.make_room(c_walk, np.ones(17))
        self.assertTrue((room[..., arms.INWARD] < c_walk[..., arms.INWARD]).all())

        # Exercise high-forearm branch (|fore| >= 1.4 rad ~ 80.2 deg) as well as hanging arms
        high = c_sprint.copy()
        high[0, :, arms.FORE] = 88.0
        turn = np.broadcast_to(np.eye(3), (17, 89, 3, 3)).copy()
        arms.pose(self.rig, turn, high)
        for j_name in ("clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "index_03_l", "thumb_03_r"):
            r = turn[:, self.rig.index[j_name]]
            np.testing.assert_allclose(np.swapaxes(r, -1, -2) @ r, np.broadcast_to(np.eye(3), r.shape), atol=1e-6)

    def test_running_arms_hang_long_past_the_hip_and_fold_twice_a_stride(self):
        phase = np.arange(400) / 400.0
        for s in (recipes.JOG_ARMS, recipes.SPRINT_ARMS):
            carry = arms.swing(s, phase)
            for i in range(2):
                elbow, upper = carry[:, i, arms.ELBOW], carry[:, i, arms.FORE]
                longest = (elbow < np.roll(elbow, 1)) & (elbow <= np.roll(elbow, -1))
                self.assertEqual(int(longest.sum()), 2)     # once on the way forward, once on the way back
                self.assertLess(elbow.min(), 35.0)
                self.assertGreater(elbow[upper.argmax()], elbow[upper.argmin()])    # folds more in front than behind
                self.assertGreater(elbow[upper.argmin()], elbow.min() + 10.0)       # and never swings back stiff
                # The forearm folds after the upper arm has come forward.
                self.assertLessEqual((elbow.argmax() - upper.argmax()) % 400, 40)
            # Her own habit: the right elbow opens further and is carried wider than the left.
            self.assertLess(carry[:, 1, arms.ELBOW].min(), carry[:, 0, arms.ELBOW].min())
            self.assertGreater(carry[:, 1, arms.OUT].mean(), carry[:, 0, arms.OUT].mean())
        # As the hands pass her hips the upper arms come in, and only there.
        for s in (recipes.JOG_ARMS, recipes.SPRINT_ARMS):
            closer = (arms.swing(replace(s, waist=0.0), phase) - arms.swing(s, phase))[:, 0, arms.OUT]
            upper = arms.swing(s, phase)[:, 0, arms.FORE]
            self.assertAlmostEqual(float(closer.max()), s.waist, places=2)
            self.assertLess(float(closer[[upper.argmax(), upper.argmin()]].max()), 0.05)
        # Without a second fold the elbow keeps one plain wave.
        plain = arms.swing(replace(recipes.JOG_ARMS, twice=0.0), phase)[:, 0, arms.ELBOW]
        self.assertEqual(int(((plain < np.roll(plain, 1)) & (plain <= np.roll(plain, -1))).sum()), 1)

    def test_running_wrists_swing_through_the_back_of_the_stride(self):
        # The old elbow fold nearly cancelled the return of the upper arm. Check the resulting wrist path,
        # including the wrap, rather than the separate angles. This fixture has longer arms than the game rig.
        phase = np.arange(200) / 200.
        for swing, lean in ((recipes.JOG_ARMS, 10.), (recipes.SPRINT_ARMS, 16.)):
            carry = arms.swing(swing, phase)
            turn = np.broadcast_to(np.eye(3), (len(phase), len(self.rig.names), 3, 3)).copy()
            body.tilt(self.rig, turn, 0., lean)
            arms.pose(self.rig, turn, carry)
            at = self.rig.forward(turn, np.zeros((len(phase), 3)))
            for i, side in enumerate("lr"):
                shoulder = at[:, self.rig.index[f"upperarm_{side}"]]
                wrist = at[:, self.rig.index[f"hand_{side}"]] - shoulder
                path = wrist[:, 0]
                self.assertLess(path.min(), -18.)  # reach back without losing the forward swing
                self.assertGreater(path.max(), 30.)
                # A sinusoidal swing peaks at pi times its span per cycle. Leave room for a faster downstroke
                # but reject a long pause followed by a rush through the waist (formerly 5.7 to 5.9).
                step = np.linalg.norm(np.roll(wrist, -1, axis=0) - wrist, axis=1)
                self.assertLess(step.max() * len(phase) / np.ptp(path), 5.)
                draw = carry[:, i, arms.DRAWN].argmax()
                upper = carry[:, i, arms.FORE].argmax()
                self.assertTrue(0. < (phase[upper] - phase[draw]) % 1. < .1)
                self.assertGreater(np.ptp(carry[:, i, arms.PALM]), 5.)
                self.assertGreater(np.ptp(carry[:, i, arms.CURL:].mean(axis=1)), 1.)

    def test_arms_in_the_air_open_sideways_and_unevenly(self):
        wide = np.array([17.0, 50.0])
        carry = moves.jump_arms(np.zeros(2), wide, np.full(2, 40.0), np.zeros(2))
        self.assertGreater(carry[0, 1, arms.OUT], carry[0, 0, arms.OUT])    # beside her the armlet needs the room
        self.assertLess(carry[1, 1, arms.OUT], carry[1, 0, arms.OUT])       # spread out, the right one stays lower
        self.assertGreater(carry[1, :, arms.OUT].min(), 33.0)
        # Falling, the left arm is the higher one and the right one follows it.
        phase = np.arange(100) / 100.0
        fall = moves.floating(phase)
        self.assertGreater((fall[:, 0, arms.OUT] - fall[:, 1, arms.OUT]).mean(), 8.0)
        self.assertGreater(int(fall[:, 1, arms.OUT].argmin()), int(fall[:, 0, arms.OUT].argmin()))
        self.assertLess(fall[..., arms.OUT].max(), 90.0)    # past level the elbow would fold the other way
        # Both stand near shoulder height with the forearms turned up, and are down again when she reaches the ground.
        self.assertGreater(fall[0, :, arms.OUT].min(), 65.0)
        self.assertLess(fall[0, :, arms.INWARD].max(), -15.0)
        self.assertLess(fall[int(100 * moves.REACH_SHARE), :, arms.OUT].max(), 60.0)
        np.testing.assert_allclose(moves.floating(np.array([1.0])), moves.floating(np.array([0.0])), atol=1e-9)

    def test_first_push_drives_the_rear_elbow_back_and_hands_over(self):
        clock = np.array([0.0, 0.1, 0.35])
        rest = np.zeros((3, 2, arms.WIDTH))
        pushed = moves.first_push(rest.copy(), clock, 24.0)
        np.testing.assert_allclose(pushed[[0, 2]], 0.0, atol=1e-9)          # nothing before the push or after it
        self.assertLess(float(pushed[1, 1, arms.FORE]), -20.0)              # the right elbow goes back
        self.assertGreater(float(pushed[1, 0, arms.FORE]), 10.0)            # while the left hand comes forward
        self.assertGreater(float(pushed[1, 1, arms.OUT]), 0.0)              # and the right hand clears her hip
        # Keep both elbows long on the first drive, even when the incoming loop is already folding an arm.
        clock = np.array([0., .10, .15, .32])
        incoming = arms.swing(recipes.JOG_ARMS, np.array([0., .35, .45, .95]))
        pushed = moves.first_push(incoming.copy(), clock, 17.)
        np.testing.assert_allclose(pushed[[0, -1]], incoming[[0, -1]], atol=1e-9)
        self.assertTrue(np.all((pushed[1:3, :, arms.ELBOW] > 20.) & (pushed[1:3, :, arms.ELBOW] < 30.)))

    def test_climbing_arms_keep_the_carry_of_the_flat_run(self):
        phase = np.arange(100) / 100.0
        for flat, climb in ((recipes.JOG_ARMS, recipes.CLIMB_JOG_ARMS), (recipes.SPRINT_ARMS, recipes.CLIMB_SPRINT_ARMS)):
            apart = arms.swing(flat, phase)[..., arms.ELBOW] - arms.swing(climb, phase)[..., arms.ELBOW]
            self.assertLess(np.abs(apart).max(), 10.0)

    def test_body_tree_rotate_tilt_head_arms_hands_wrists(self):
        r = self.rig
        turn = np.broadcast_to(np.eye(3), (6, 89, 3, 3)).copy()

        # tree includes top and descendants
        leg_tree = body.tree(r, "thigh_l")
        self.assertIn(r.index["thigh_l"], leg_tree)
        self.assertIn(r.index["ball_l"], leg_tree)

        # rotate accepts both 2D single rotation matrix and 3D per-frame array
        body.rotate(r, turn, "spine_05", rig_mod.about([1.0, 0.0, 0.0], 10.0))
        np.testing.assert_allclose(body.side_lean(r, turn), 10.0, atol=1e-5)

        # tilt moves trunk while preserving legs unchanged
        legs_before = turn[:, r.index["thigh_l"]].copy()
        body.tilt(r, turn, 5.0, 15.0, 8.0)
        np.testing.assert_allclose(turn[:, r.index["thigh_l"]], legs_before, atol=1e-7)

        # steady_head with keep=0 pulls head back toward target
        body.steady_head(r, turn, np.eye(3), keep=0.0)
        np.testing.assert_allclose(turn[:, r.index["head"]], np.broadcast_to(np.eye(3), (6, 3, 3)), atol=1e-5)

        # body.arms exercises front!=0, elbow>0, bend!=None, and elbow=0
        body.arms(r, turn, {"l": 12.0, "r": 12.0}, elbow=20.0, bend={"l": 8.0, "r": 8.0}, front=10.0)
        body.arms(r, turn, {"l": 0.0, "r": 0.0}, elbow=0.0, bend=None, front=0.0)

        # hands curls fingers
        body.hands(r, turn, body.RELAXED)
        self.assertFalse(np.allclose(turn[:, r.index["index_01_l"]], turn[:, r.index["index_metacarpal_l"]]))

        # soften_wrists caps extreme wrist bend below limit
        turn[:, r.index["hand_l"]] = turn[:, r.index["lowerarm_l"]] @ rig_mod.about([0.0, 1.0, 0.0], 75.0)
        body.soften_wrists(r, turn, keep=1.0, limit=25.0)
        rel = np.swapaxes(turn[:, r.index["lowerarm_l"]], -1, -2) @ turn[:, r.index["hand_l"]]
        ang = np.degrees(np.linalg.norm(rig_mod.log(rel), axis=1))
        self.assertTrue((ang < 25.0).all())


# ---------------------------------------------------------------------------
# 4. engine.py and preview.py tests
# ---------------------------------------------------------------------------

class TestEngineAndPreview(unittest.TestCase):
    def setUp(self):
        self.root = _SHARED_ROOT
        self.rig = _SHARED_RIG
        self.body = _SHARED_BODY
        self.soles = _SHARED_SOLES

    def test_soles_contact_foot_pose_hermite_track_close(self):
        sl = self.soles["l"]
        self.assertLess(sl.heel[0], sl.ball[0])
        self.assertLess(sl.ball[0], sl.toe[0])
        self.assertAlmostEqual(sl.lift, 0.2, places=3)

        # Contact with spin and both negative (heel) & positive (toe bend > free) pitches
        c = engine.Contact(
            "l", 0.0, 1.0, (10.0, 9.5, 0.0), yaw=5.0,
            pitch=((0.0, -15.0), (0.3, 0.0), (0.7, 30.0), (1.0, 60.0)),
            spin=((0.0, 0.0), (0.5, 45.0), (1.0, 90.0)),
        )
        t = np.linspace(0.0, 1.0, 11)
        ankle, foot, toes, ball = c.pose(sl, t)
        self.assertEqual(ankle.shape, (11, 3))
        # At pitch=0 (t=0.3), ball stays at contact.at XY while foot rotates by yaw+spin
        self.assertAlmostEqual(float(ball[3, 0]), 10.0, delta=0.5)
        self.assertAlmostEqual(float(ball[3, 1]), 9.5, delta=0.5)
        self.assertFalse(np.allclose(foot[-1], toes[-1]))

        # hermite matches boundary values and slopes
        ht = np.array([0.0, 1e-4, 1.0 - 1e-4, 1.0])
        hv = engine.hermite(ht, 0.0, 1.0, np.array([1.0, 2.0]), np.array([3.0, -1.0]), np.array([4.0, 5.0]), np.array([-2.0, 0.5]))
        np.testing.assert_allclose(hv[0], [1.0, 2.0], atol=1e-7)
        np.testing.assert_allclose(hv[-1], [4.0, 5.0], atol=1e-7)
        np.testing.assert_allclose((hv[1] - hv[0]) / 1e-4, [3.0, -1.0], atol=1e-3)

        # Track periodic and non-periodic interpolation
        ts = np.linspace(0.0, 1.0, 9)
        rots = np.stack([rig_mod.about([0.0, 0.0, 1.0], 20.0 * np.sin(2.0 * np.pi * ts))], 1)
        pos = np.stack([np.sin(2.0 * np.pi * ts), np.zeros_like(ts), np.zeros_like(ts)], 1)
        tr_p = engine.Track(ts, rots, pos, periodic=True)
        r_out, p_out = tr_p(ts)
        np.testing.assert_allclose(r_out, rots, atol=1e-5)
        np.testing.assert_allclose(p_out, pos, atol=1e-5)

        # close smooths and resamples periodic signal (both harmonics < Nyquist and >= Nyquist)
        wave = np.sin(2.0 * np.pi * np.linspace(0.0, 1.0, 17))[:, None]
        closed = engine.close(wave, harmonics=3, points=32)
        self.assertEqual(closed.shape, (32, 1))
        self.assertAlmostEqual(float(closed[0, 0]), 0.0, delta=1e-4)
        closed_high = engine.close(wave, harmonics=20, points=32)
        self.assertEqual(closed_high.shape, (32, 1))

    def test_feet_step_over_solve_leg_settle_align_and_ease(self):
        r = self.rig
        t = np.linspace(0.0, 1.0, 61)
        plan = [
            engine.Contact("l", -0.2, 0.25, (0.0, 9.5, 0.0)),
            engine.Contact("l", 0.25, 0.2505, (0.0, 9.5, 0.0)),  # < 1e-3 gap exercises continue
            engine.Contact("l", 0.70, 1.15, (60.0, 9.5, 17.0)),
            engine.Contact("r", 0.20, 0.65, (30.0, -9.5, 8.5)),
            engine.Contact("r", 0.90, 1.25, (90.0, -9.5, 25.5)),
        ]
        # Guides intentionally dip below floor so clearance loop and heel/stairs/fade/span run
        ankle_guide = {
            "l": lambda x: np.stack([60.0 * x, np.full_like(x, 9.5), np.full_like(x, 1.0)], 1),
            "r": lambda x: np.stack([60.0 * x, np.full_like(x, -9.5), np.full_like(x, 1.0)], 1),
        }
        foot_guide = {
            "l": lambda x: np.broadcast_to(rig_mod.about([0.0, 1.0, 0.0], 25.0), (len(x), 3, 3)).copy(),
            "r": lambda x: np.broadcast_to(rig_mod.about([0.0, 1.0, 0.0], 25.0), (len(x), 3, 3)).copy(),
        }
        stairs = {"tread": 29.5, "rise": 17.0}
        profile = lambda x: 17.0 * np.round(x / 29.5)
        res = engine.feet(
            r, self.soles, plan, t, ankle_guide, foot_guide,
            clearance=2.0, profile=profile, span=(0.05, 0.95), stairs=stairs,
            low=(8.0, 35.0, 10.0, 4.0), fade=(0.45, 0.35), heel=(2.0, 0.45),
        )
        # Swinging foot lifted well above the 1.0 cm guide floor dip
        self.assertGreater(float(res["l"][0][28, 2]), 5.0)

        # Also test non-fade, non-stair flat path that needs no clearance lift
        flat_plan = [engine.Contact("l", 0.0, 0.3, (0.0, 9.5, 0.0)), engine.Contact("l", 0.7, 1.0, (40.0, 9.5, 0.0)),
                     engine.Contact("r", 0.2, 0.8, (20.0, -9.5, 0.0))]
        high_guide = {
            "l": lambda x: np.stack([40.0 * x, np.full_like(x, 9.5), np.full_like(x, 22.0)], 1),
            "r": lambda x: np.stack([40.0 * x, np.full_like(x, -9.5), np.full_like(x, 22.0)], 1),
        }
        res_flat = engine.feet(r, self.soles, flat_plan, t, high_guide, foot_guide, clearance=1.0)
        self.assertEqual(res_flat["l"][0].shape, (61, 3))

        # settle lowers high pelvis so planted leg does not hyperextend (both periodic=True & False)
        turn = np.broadcast_to(np.eye(3), (61, 89, 3, 3)).copy()
        pelvis = np.stack([40.0 * t, np.zeros_like(t), np.full_like(t, 96.0)], 1)
        planted = {"l": (t <= 0.3) | (t >= 0.7), "r": (t >= 0.2) & (t <= 0.8)}
        settled, drop = engine.settle(r, turn, pelvis, res_flat, planted, 1.0 / 60.0, periodic=True)
        self.assertGreater(float(drop.max()), 1.0)
        _, drop_zero = engine.settle(r, turn, settled - [0.0, 0.0, 15.0], res_flat, planted, 1.0 / 60.0, periodic=False)
        self.assertAlmostEqual(float(drop_zero.max()), 0.0, places=5)

        # solve_leg with own, aim, and tight knock clamps inward knee without stretching bones
        at = r.forward(turn, settled)
        free = engine.airborne(flat_plan, "l", t)
        aim_dir = np.tile([1.0, -0.5, 0.0], (61, 1))
        aim_dir = rig_mod.unit(aim_dir)
        engine.solve_leg(
            r, "l", turn, at, *res_flat["l"], free,
            own=np.full(61, 0.5), knock=engine.swing_knock(free, 1.0, 4.0), aim=(aim_dir, np.full(61, 0.5)),
        )
        at2 = r.forward(turn, settled)
        np.testing.assert_allclose(np.linalg.norm(at2[:, r.index["calf_l"]] - at2[:, r.index["thigh_l"]], axis=1), r.leg["l"][0], atol=1e-4)

        # align_hinges leaves every joint position unchanged
        before_align = r.forward(turn, settled)
        engine.align_hinges(r, turn, before_align)
        np.testing.assert_allclose(r.forward(turn, settled), before_align, atol=1e-5)

        # ease_running_ankles reduces extreme shin-foot angle in high swing (with and without running tail)
        turn_kick = turn.copy()
        turn_kick[:, r.index["foot_l"]] = turn_kick[:, r.index["calf_l"]] @ rig_mod.about([0.0, 1.0, 0.0], 55.0)
        at_kick = before_align.copy()
        at_kick[:, r.index["foot_l"], 2] = 28.0
        engine.ease_running_ankles(r, turn_kick, at_kick, flat_plan, 60, running=turn[-20:].copy())
        after_angle = np.degrees(np.linalg.norm(rig_mod.log(
            turn_kick[:, r.index["calf_l"]] @ np.swapaxes(turn_kick[:, r.index["foot_l"]], -1, -2)
        ), axis=1))
        self.assertLess(float(after_angle[30]), 40.0)

    def test_engine_signs_thresholds_and_ik_invariants(self):
        r = self.rig
        sl, sr = self.soles["l"], self.soles["r"]
        # Exact sole geometry & left/right Y-sign symmetry
        np.testing.assert_allclose(sl.heel, [-3.2, 9.0, 0.2], atol=1e-5)
        np.testing.assert_allclose(sl.toe, [16.9, 9.5, 0.2], atol=1e-5)
        np.testing.assert_allclose(sr.heel, [-3.2, -9.0, 0.2], atol=1e-5)
        np.testing.assert_allclose(sr.toe, [16.9, -9.5, 0.2], atol=1e-5)

        # foot_pose: heel strike (<0), free toe bend (0..24), clamped toe bend (>24), and yaw sign
        c0 = engine.Contact("l", 0.0, 1.0, (10.0, 9.5, 1.0), yaw=30.0)
        pitches = np.array([-20.0, 0.0, 15.0, 60.0])
        ankle, foot, toes, ball = engine.foot_pose(sl, c0, pitches)
        base_rot = rig_mod.about([0.0, 0.0, 1.0], 30.0)
        flat_ball = np.array([10.0, 9.5, 1.0 + sl.ball[2] - sl.lift])
        # Flat (pitch=0): ball sits at flat_ball, foot==toes==base_rot, +yaw turns +X toward +Y
        np.testing.assert_allclose(ball[1], flat_ball, atol=1e-5)
        np.testing.assert_allclose(foot[1], base_rot, atol=1e-6)
        np.testing.assert_allclose(toes[1], base_rot, atol=1e-6)
        self.assertAlmostEqual(float((foot[1] @ [1.0, 0.0, 0.0])[1]), 0.5, places=6)
        # Heel strike (pitch=-20): foot==toes, ball lifts strictly UP above flat_ball
        np.testing.assert_allclose(foot[0], base_rot @ rig_mod.about([0.0, 1.0, 0.0], -20.0), atol=1e-6)
        np.testing.assert_allclose(toes[0], foot[0], atol=1e-6)
        self.assertGreater(float(ball[0, 2]), float(flat_ball[2]) + 4.0)
        # Below free bend (pitch=+15 < 24): toes stay flat at base_rot, ball stays pinned, ankle lifts UP
        np.testing.assert_allclose(toes[2], base_rot, atol=1e-6)
        np.testing.assert_allclose(foot[2], base_rot @ rig_mod.about([0.0, 1.0, 0.0], 15.0), atol=1e-6)
        np.testing.assert_allclose(ball[2], flat_ball, atol=1e-5)
        self.assertGreater(float(ankle[2, 2]), float(ankle[1, 2]) + 2.0)
        # Above free bend (pitch=+60 > 24): asymptotic bend in (24, 38), toes tip by (60 - bend), ball lifts UP
        exp_bend = 24.0 + (engine.TOE_BEND - 24.0) * (1.0 - np.exp(-(60.0 - 24.0) / (engine.TOE_BEND - 24.0)))
        np.testing.assert_allclose(toes[3], base_rot @ rig_mod.about([0.0, 1.0, 0.0], 60.0 - exp_bend), atol=1e-5)
        self.assertGreater(float(ball[3, 2]), float(flat_ball[2]) + 1.0)

        # Contact.pose spin rotates ankle counter-clockwise (+Y) around (at.x, at.y, 0)
        c_spin = engine.Contact("l", 0.0, 1.0, (10.0, 9.5, 0.0), yaw=0.0, pitch=((0.0, 0.0), (1.0, 0.0)),
                                spin=((0.0, 0.0), (1.0, 90.0)))
        ank_s, foot_s, _, _ = c_spin.pose(sl, np.array([0.0, 1.0]))
        np.testing.assert_allclose(foot_s[1] @ [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], atol=1e-6)
        np.testing.assert_allclose(ank_s[1, :2] - [10.0, 9.5], [-(ank_s[0, 1] - 9.5), ank_s[0, 0] - 10.0], atol=1e-5)

        # hermite midpoint formula & endpoint clamping
        p0, v0, p1, v1 = np.array([1.0, 2.0]), np.array([4.0, -2.0]), np.array([5.0, 0.0]), np.array([-2.0, 6.0])
        h_vals = engine.hermite(np.array([-1.0, 1.0, 2.0, 3.0, 5.0]), 1.0, 3.0, p0, v0, p1, v1)
        np.testing.assert_allclose(h_vals[0], p0, atol=1e-7)
        np.testing.assert_allclose(h_vals[4], p1, atol=1e-7)
        np.testing.assert_allclose(h_vals[2], 0.5 * (p0 + p1) + (5.0 / 32.0) * 2.0 * (v0 - v1), atol=1e-7)

        # shorten, swing_knock, and airborne exact values & thresholds
        sh = engine.shorten(np.array([70.0, 80.0, 90.0, 500.0]), 80.0, 100.0)
        np.testing.assert_allclose(sh[:2], [70.0, 80.0], atol=1e-7)
        self.assertAlmostEqual(float(sh[2]), 80.0 + 20.0 * (1.0 - np.exp(-0.5)), places=6)
        self.assertLess(float(sh[3]), 100.0)
        sk = engine.swing_knock(np.array([0.0, 0.5, 1.0]), 2.0, 30.0)
        np.testing.assert_allclose(sk, [30.0, 2.0 + 28.0 * 0.5 ** 6, 2.0], atol=1e-7)
        ab_plan = [engine.Contact("l", 0.0, 0.2, (0.0, 9.5, 0.0)), engine.Contact("l", 0.8, 1.0, (40.0, 9.5, 0.0))]
        ab = engine.airborne(ab_plan, "l", np.array([0.1, 0.2, 0.2 + 0.17 * 0.6, 0.5, 0.2 + 0.83 * 0.6, 0.9]))
        np.testing.assert_allclose(ab, [0.0, 0.0, 0.5, 1.0, 0.5, 0.0], atol=1e-6)

        # step_over exact sign directions for late (-X), wide (+Y left / -Y right), and room (-Z)
        s_arr = np.array([0.0, 0.5, 0.84, 1.0])
        ank_in = np.tile([20.0, 9.5, 50.0], (4, 1))
        ft_in = np.broadcast_to(rig_mod.about([0.0, 1.0, 0.0], 45.0), (4, 3, 3)).copy()
        stairs_d = {"tread": 30.0, "rise": 17.0}
        ank_l, _ = engine.step_over(sl, engine.Contact("l", 1.0, 1.5, (40.0, 9.5, 17.0)), stairs_d, (8.0, 35.0, 10.0, 4.0), s_arr, ank_in, ft_in)
        ank_r, _ = engine.step_over(sr, engine.Contact("r", 1.0, 1.5, (40.0, -9.5, 17.0)), stairs_d, (8.0, 35.0, 10.0, 4.0), s_arr, ank_in, ft_in)
        self.assertAlmostEqual(float(ank_l[1, 1] - 9.5), 4.0, places=5)
        self.assertAlmostEqual(float(ank_r[1, 1] - 9.5), -4.0, places=5)
        self.assertLess(float(ank_l[2, 0]), 15.0)
        self.assertLess(float(ank_l[1, 2]), 48.0)

        # solve_leg reach clamping, knock outward direction (+Y left, -Y right), and align_hinges axis alignment
        t_ik = np.broadcast_to(np.eye(3), (2, 89, 3, 3)).copy()
        t_ik[:, r.index["thigh_l"]] = rig_mod.about([0.0, 1.0, 0.0], -30.0)
        t_ik[:, r.index["calf_l"]] = rig_mod.about([0.0, 1.0, 0.0], 30.0)
        at_ik = r.forward(t_ik, np.tile([0.0, 0.0, 89.0], (2, 1)))
        full_l = sum(r.leg["l"])
        # Target reachable at 0.85*full vs hyperextended at 1.2*full
        hip_l = at_ik[0, r.index["thigh_l"]]
        targ = np.array([hip_l + [0.0, 0.0, -0.85 * full_l], hip_l + [0.0, 0.0, -1.2 * full_l]])
        ft_id = np.broadcast_to(np.eye(3), (2, 3, 3)).copy()
        aim_inward = (np.tile(rig_mod.unit(np.array([0.4, -0.9, 0.0])), (2, 1)), np.ones(2))
        ank_out, short_by = engine.solve_leg(r, "l", t_ik, at_ik, targ, ft_id, ft_id, np.array([0.0, 0.0]), knock=2.0, aim=aim_inward)
        np.testing.assert_allclose(ank_out[0], targ[0], atol=1e-4)
        self.assertAlmostEqual(float(short_by[0]), 0.0, places=5)
        self.assertGreater(float(short_by[1]), 10.0)
        at_after = r.forward(t_ik, np.tile([0.0, 0.0, 89.0], (2, 1)))
        # With knock=2.0 on left leg, knee cannot fall far inward (-Y) of hip_l[1]=9.0
        self.assertGreater(float(at_after[0, r.index["calf_l"], 1]), float(hip_l[1]) - 3.0)

        # align_hinges aligns thigh sideways vector [0,-1,0] to true knee hinge when bent, ignores straight leg
        t_rot = t_ik.copy()
        t_rot[0, r.index["thigh_l"]] = rig_mod.about([0.0, 0.0, 1.0], 25.0) @ t_rot[0, r.index["thigh_l"]]
        t_rot[1, r.index["thigh_l"]] = np.eye(3)
        t_rot[1, r.index["calf_l"]] = np.eye(3)
        at_rot = r.forward(t_rot, np.tile([0.0, 0.0, 89.0], (2, 1)))
        straight_before = t_rot[1, r.index["thigh_l"]].copy()
        engine.align_hinges(r, t_rot, at_rot)
        np.testing.assert_allclose(t_rot[1, r.index["thigh_l"]], straight_before, atol=1e-6)
        hip0, knee0, ank0 = (at_rot[0, r.index[k]] for k in ("thigh_l", "calf_l", "foot_l"))
        line0 = rig_mod.unit(ank0 - hip0)
        bent0 = (knee0 - hip0) - np.dot(knee0 - hip0, line0) * line0
        hinge0 = rig_mod.unit(np.cross(line0, bent0))
        along0 = rig_mod.unit(knee0 - hip0)
        side_now = rig_mod.unit((t_rot[0, r.index["thigh_l"]] @ [0.0, -1.0, 0.0]) - np.dot(t_rot[0, r.index["thigh_l"]] @ [0.0, -1.0, 0.0], along0) * along0)
        hinge_perp = rig_mod.unit(hinge0 - np.dot(hinge0, along0) * along0)
        self.assertGreater(float(np.dot(side_now, hinge_perp)), 0.999)

        # ease_running_ankles height threshold (z<=11.5 untouched, z>=20 mid-swing shortened to ~25 deg, 4-frame fade, planted untouched)
        t_ea = np.broadcast_to(np.eye(3), (7, 89, 3, 3)).copy()
        t_ea[:, r.index["foot_l"]] = rig_mod.about([0.0, 1.0, 0.0], 55.0)
        t_ea[:, r.index["ball_l"]] = rig_mod.about([0.0, 1.0, 0.0], 70.0)
        rel_ball_before = np.swapaxes(t_ea[:, r.index["foot_l"]], -1, -2) @ t_ea[:, r.index["ball_l"]]
        at_ea = np.zeros((7, 89, 3))
        at_ea[:, r.index["foot_l"], 2] = [10.0, 26.0, 26.0, 26.0, 26.0, 26.0, 26.0]
        engine.ease_running_ankles(r, t_ea, at_ea, [engine.Contact("l", 6.0 / 60.0, 1.0, (0.0, 9.5, 0.0))], 60)
        ang_ea = np.degrees(np.linalg.norm(rig_mod.log(t_ea[:, r.index["calf_l"]] @ np.swapaxes(t_ea[:, r.index["foot_l"]], -1, -2)), axis=1))
        full_short = float(engine.shorten(np.array([55.0]), 20.0, 25.0)[0])
        self.assertAlmostEqual(float(ang_ea[0]), 55.0, places=4)                         # z=10.0 <= 11.5 untouched
        self.assertAlmostEqual(float(ang_ea[1]), full_short, places=2)                   # 5 frames before contact: full ease
        self.assertAlmostEqual(float(ang_ea[5]), 55.0 - 0.15625 * (55.0 - full_short), places=2)  # 1 frame before contact: 0.25^2*(3-0.5) fade
        self.assertAlmostEqual(float(ang_ea[6]), 55.0, places=4)                         # planted frame untouched
        rel_ball_after = np.swapaxes(t_ea[:, r.index["foot_l"]], -1, -2) @ t_ea[:, r.index["ball_l"]]
        np.testing.assert_allclose(rel_ball_after, rel_ball_before, atol=1e-5)

    def test_preview_body_pose_draw_sheet_and_mismatch_error(self):
        # Mismatched joint names raises ValueError
        bad_mesh = self.root / "bad_mesh.npz"
        np.savez(bad_mesh, names=np.array(["wrong"] * 89))
        with self.assertRaisesRegex(ValueError, "Mesh and rig differ"):
            preview.Body(bad_mesh, self.rig)

        # Identity turn + bind positions reproduces vertices exactly; pelvis shift moves trunk vertices
        id_turn = np.broadcast_to(np.eye(3), (1, 89, 3, 3)).copy()
        bind_at = self.rig.forward(id_turn, np.array([[0.0, 0.0, 89.0]]))[0]
        np.testing.assert_allclose(self.body.pose(id_turn[0], bind_at), self.body.v, atol=1e-4)
        shifted_at = self.rig.forward(id_turn, np.array([[0.0, 0.0, 99.0]]))[0]
        posed = self.body.pose(id_turn[0], shifted_at)
        self.assertAlmostEqual(float((posed[0] - self.body.v[0])[2]), 10.0, places=3)

        # Draw side view with stair treads, and front view without floor
        treads = [(-30.0, 0.0, 0.0), (0.0, 30.0, 17.0), (30.0, 60.0, 34.0)]
        img_side = self.body.draw(self.body.v, preview.VIEWS["side"], scale=1.0, size=(80, 120), floor=True, ground=treads)
        img_front = self.body.draw(self.body.v, preview.VIEWS["front"], scale=1.0, size=(80, 120), floor=False, ground=treads)
        self.assertIsInstance(img_side, Image.Image)
        self.assertEqual(img_side.size, (80, 120))
        self.assertGreater(int(np.asarray(img_side).std()), 5)
        self.assertEqual(img_front.size, (80, 120))

        # Contact sheet saves tiled PNG
        out_png = self.root / "sheets" / "test_sheet.png"
        preview.sheet([[img_side, img_front]], [["side", "front"]], out_png)
        self.assertTrue(out_png.is_file())
        with Image.open(out_png) as saved:
            self.assertEqual(saved.size, (160, 120))


# ---------------------------------------------------------------------------
# 5. End-to-end recipes, loops, moves, check, and build_clips tests
# ---------------------------------------------------------------------------

class TestFullPipelineRecipesLoopsMovesCheckAndCli(unittest.TestCase):
    _ACTIVE_LOOPS = {"Walk": 20, "Jog": 28, "Sprint": 24, "StairUpJog": 16}

    @classmethod
    def setUpClass(cls):
        cls.root = _SHARED_ROOT
        cls.work = _SHARED_ROOT
        cls.bvh_src = _SHARED_ROOT / "bvh"
        _populate_bvh_source(cls.bvh_src)
        selected = [
            replace(g, frames=cls._ACTIVE_LOOPS[g.name], stride=g.stride * cls._ACTIVE_LOOPS[g.name] / g.frames)
            if g.name in ("Jog", "Sprint")
            else replace(g, frames=cls._ACTIVE_LOOPS[g.name])
            for g in recipes.LOOPS
            if g.name in cls._ACTIVE_LOOPS
        ]
        orig_idle = moves.Maker.idle

        def _fast_idle(self, take="Male2_A2_Sway", start=1.0, seconds=1.5, harmonics=8, keep=0.16):
            return orig_idle(self, take=take, start=start, seconds=seconds, harmonics=harmonics, keep=keep)

        with (
            mock.patch.object(build_clips, "SOURCE", cls.bvh_src),
            mock.patch.object(recipes, "LOOPS", selected),
            mock.patch.object(moves, "PAD", 3),
            mock.patch.object(moves.Maker, "idle", _fast_idle),
        ):
            cls.studio = build_clips.Studio(cls.work)
            cls.clips = cls.studio.clips()

    def test_recipes_catalog_and_calibration(self):
        names = [g.name for g in recipes.LOOPS]
        self.assertEqual(len(names), 9)
        for expected in ("Walk", "Jog", "Sprint", "StairUpWalk", "StairDownWalk", "StairUpJog", "StairDownJog", "StairUpSprint", "StairDownSprint"):
            self.assertIn(expected, names)
        for g in recipes.LOOPS:
            self.assertIn(g.take.split("_")[0], recipes.CALIBRATION)
            self.assertGreater(g.frames, 10)
            self.assertGreater(g.stride, 50.0)

    def test_running_weight_alternates_under_the_striking_foot(self):
        jog = next(g for g in recipes.LOOPS if g.name == "Jog")
        self.assertAlmostEqual(jog.stride * loops.FPS / jog.frames, 380.)
        self.assertAlmostEqual(2. * loops.FPS / jog.frames, 3.3, delta=.05)
        for held in jog.duty:
            self.assertAlmostEqual(held, .37, delta=.03)

        for gait in recipes.LOOPS:
            if gait.name not in ("Jog", "Sprint"):
                self.assertIsNone(gait.transfer)
                continue
            with self.subTest(gait=gait.name):
                # Start with a quiet upper body. The pelvis leads before contact,
                # tips over that leg after it and returns without turning the ribs.
                stride = loops.Stride(self.studio.rig, self.studio.soles, gait, self.studio.take)
                count = len(stride.phase)
                stride.pelvis = np.zeros((count, 3))
                turn = np.tile(np.eye(3), (count, len(stride.rig.index), 1, 1))
                stride.transfer_weight(turn, *gait.transfer)
                pelvis = stride.rig.index["pelvis"]
                hips = turn[:, pelvis]
                for phase, side in ((0., 1.), (.5, -1.)):
                    before = np.argmin(abs(stride.phase - (phase - .1)))
                    after = np.argmin(abs(stride.phase - (phase + .1)))
                    self.assertLess(side * hips[before, 1, 0], -.10)
                    self.assertGreater(side * hips[after, 2, 1], .04)
                    self.assertGreater(side * stride.pelvis[after, 1], 1.)
                np.testing.assert_allclose(np.linalg.det(hips), 1., atol=1.e-7)
                np.testing.assert_allclose(hips[0], hips[-1], atol=1.e-7)
                others = np.delete(turn, pelvis, axis=1)
                np.testing.assert_array_equal(others, np.broadcast_to(np.eye(3), others.shape))

    def test_loops_closure_stairs_warp_error_and_knee_lift(self):
        # Built loops close seamlessly, match target speeds, and climb expected stair rise
        for name, expected_frames in self._ACTIVE_LOOPS.items():
            g = next(item for item in recipes.LOOPS if item.name == name)
            clip = self.clips[name]
            self.assertTrue(clip.loop)
            self.assertEqual(len(clip.turn), expected_frames + 1)
            np.testing.assert_allclose(clip.turn[0], clip.turn[-1], atol=1e-7)
            np.testing.assert_allclose(clip.pelvis[0], clip.pelvis[-1], atol=1e-7)
            expected_stride = g.stride * expected_frames / g.frames if name in ("Jog", "Sprint") else g.stride
            self.assertAlmostEqual(clip.speed, expected_stride / (expected_frames / loops.FPS), places=4)
            if g.stairs:
                expected_climb = g.stairs["rise"] * g.stairs["treads"] * 2.0
                self.assertAlmostEqual(float(clip.root[-1, 2] - clip.root[0, 2]), expected_climb, places=3)

        # warp rejects inverted contact order
        with self.assertRaisesRegex(ValueError, "Contact order differs"):
            loops.warp((0.0, 0.8, 0.5, 0.9, 1.0), (0.0, 0.3, 0.5, 0.8, 1.0))

        # Exercise optional gait.knee lift in Stride.ankle_by_path without duplicating setup
        jog_gait = replace(next(g for g in recipes.LOOPS if g.name == "Jog"), frames=16)
        with mock.patch.object(build_clips, "SOURCE", self.bvh_src):
            stride = loops.Stride(self.studio.rig, self.studio.soles, jog_gait, self.studio.take)
            stride.trunk(self.studio.take)
        mid_t = np.array([0.66 * stride.seconds])
        z_base = float(stride.ankle_by_path(mid_t, 0)[0, 2])
        stride.gait = replace(jog_gait, knee=6.0)
        z_lift = float(stride.ankle_by_path(mid_t, 0)[0, 2])
        self.assertGreater(z_lift - z_base, 4.0)

    def test_moves_catalog_kinematics_and_helpers(self):
        expected_moves = {
            "Idle", "IdleShift", "JogStart", "SprintStart",
            "JogStopL", "JogStopR", "SprintStopL", "SprintStopR",
            "JogStopAirL", "JogStopAirR", "PivotL", "PivotR",
            "JogPivotL", "JogPivotR", "TurnL90", "TurnR90", "TurnL180", "TurnR180",
            "JumpRunL", "JumpRunR", "JumpRiseStand", "Fall", "Land",
        }
        self.assertTrue(expected_moves.issubset(self.clips.keys()))

        # Looping moves close cleanly
        for name in ("Idle", "Fall"):
            c = self.clips[name]
            self.assertTrue(c.loop)
            np.testing.assert_allclose(c.turn[0], c.turn[-1], atol=1e-7)
            np.testing.assert_allclose(c.pelvis[0], c.pelvis[-1], atol=1e-7)

        # Turns end facing the requested angle
        for name, deg in (("TurnL90", 90.0), ("TurnR90", -90.0), ("TurnL180", 180.0), ("TurnR180", -180.0)):
            fore = self.clips[name].turn[-1, self.studio.rig.index["pelvis"]] @ np.array([1.0, 0.0, 0.0])
            yaw = float(np.degrees(np.arctan2(fore[1], fore[0])))
            diff = abs((yaw - deg + 180.0) % 360.0 - 180.0)
            self.assertLess(diff, 15.0, f"{name} ended at {yaw:.1f} deg")

        # Pivots reverse root travel direction
        for name in ("PivotL", "PivotR", "JogPivotL", "JogPivotR"):
            root_x = self.clips[name].root[:, 0]
            self.assertGreater(root_x[1] - root_x[0], 0.0)
            self.assertLess(root_x[-1] - root_x[-2], 0.0)

        # Airborne clips have zero ground contacts; Land plants both feet
        for name in ("JumpRunL", "JumpRunR", "JumpRiseStand"):
            self.assertEqual(self.clips[name].contacts, [])
        self.assertEqual(self.clips["Fall"].contacts, [])
        self.assertEqual({c.side for c in self.clips["Land"].contacts}, {"l", "r"})

        # Single-point keys(), ramp() extrapolation outside endpoints, and capture(..., level=False)
        const_fn = moves.keys((1.0, (3.0, 4.0)))
        np.testing.assert_allclose(const_fn(np.array([-5.0, 0.0, 9.0])), np.tile([3.0, 4.0], (3, 1)))
        path_fn = moves.ramp([(0.0, 100.0), (1.0, 0.0)])
        self.assertAlmostEqual(float(path_fn(-0.5)), -50.0, places=5)
        self.assertAlmostEqual(float(path_fn(0.5)), 37.5, places=5)
        self.assertAlmostEqual(float(path_fn(2.0)), 50.0, places=5)

        with mock.patch.object(build_clips, "SOURCE", self.bvh_src):
            maker = moves.Maker(self.studio.rig, self.studio.soles, self.studio.take, dict(self.clips))
            # Walk has a wrap-around contact with c.on < 0, exercising footfalls() skip branch
            walk_falls = maker.footfalls("Walk", moves.STILL, 0.0, 0.0, cycles=(0,))
            self.assertEqual({c.side for c in walk_falls}, {"l", "r"})
            layer = maker.capture("Male2_C2_RunToStand", ((0.0, 10.0), (0.5, 25.0)), level=False)
            r_cap, p_cap = layer(np.array([-0.1, 0.25, 0.6]))
            self.assertEqual(r_cap.shape, (3, 89, 3, 3))
            self.assertEqual(p_cap.shape, (3, 3))

    def test_moves_math_timing_signs_and_kinematics(self):
        # ease() exact quintic smoothstep & boundary clamping
        np.testing.assert_allclose(
            moves.ease(np.array([-1.0, 1.0, 1.5, 2.0, 3.0, 5.0]), 1.0, 3.0),
            [0.0, 0.0, 0.103515625, 0.5, 1.0, 1.0],
            atol=1e-7,
        )

        # run_on() exact clamping outside [start, back], overshoot peak=end at stop, and continuity
        t_ro = np.linspace(0.0, 1.0, 101)
        now_ro = np.minimum(180.0, 400.0 * t_ro)
        ro = moves.run_on(t_ro, now_ro, 0.20, 0.40, 195.0, 0.70)
        np.testing.assert_allclose(ro[t_ro < 0.20], now_ro[t_ro < 0.20], atol=1e-7)
        np.testing.assert_allclose(ro[t_ro > 0.70], now_ro[t_ro > 0.70], atol=1e-7)
        self.assertAlmostEqual(float(ro[40]), 195.0, places=5)
        self.assertGreater(float(ro[30]), float(now_ro[30]))

        # ramp() piecewise acceleration, constant cruise, deceleration/reversal, and extrapolation
        p_multi = moves.ramp([(0.0, 0.0), (0.5, 200.0), (1.0, 200.0), (1.5, -100.0)])
        np.testing.assert_allclose(
            p_multi(np.array([-0.5, 0.25, 0.5, 1.0, 1.5, 2.0])),
            [0.0, 12.5, 50.0, 150.0, 175.0, 125.0],
            atol=1e-5,
        )

        # leave() exact contact fraction and peak
        lv = moves.leave(0.20, 0.10, 26.0)
        self.assertEqual(lv[0], (0.0, 0.0))
        self.assertAlmostEqual(lv[1][0], (0.20 - 0.10 + 9.0) / (0.20 + 9.0), places=7)
        self.assertEqual(lv[2], (1.0, 26.0))

        # balanced(): the outside arm opens, the inside one is drawn back, and the armlet always gets its room (+3.2)
        clock = np.linspace(0.0, 0.5, 31)
        to_right, to_left = moves.balanced(1.0, clock), moves.balanced(-1.0, clock)
        np.testing.assert_allclose(to_right[:, 0, arms.FORE], to_left[:, 1, arms.FORE], atol=1e-9)
        np.testing.assert_allclose(to_right[:, 0, arms.OUT] + 3.2, to_left[:, 1, arms.OUT], atol=1e-9)
        np.testing.assert_allclose(to_right[:, 1, arms.OUT] - 3.2, to_left[:, 0, arms.OUT], atol=1e-9)
        for carry, outside, inside in ((to_right, 0, 1), (to_left, 1, 0)):
            self.assertLess(carry[..., arms.ELBOW].max(), 60.0)   # as low as in her run
            # Over the planted foot neither arm rests: the outside one swings round while the inside elbow draws back.
            planted = (clock > 0.24) & (clock < 0.34)
            self.assertTrue((np.diff(carry[planted, outside, arms.FORE]) > 0.5).all())
            self.assertTrue((np.diff(carry[planted, inside, arms.FORE]) < -0.5).all())

        # A sprint reversal swings the outside arm half as far and the inside one less than that, so that she can turn back beside a wall.
        near = moves.balanced(1.0, clock, 0.5, 0.3)
        self.assertAlmostEqual(float(np.ptp(near[:, 0, arms.FORE])), 0.5 * float(np.ptp(to_right[:, 0, arms.FORE])), places=6)
        self.assertAlmostEqual(float(np.ptp(near[:, 1, arms.OUT])), 0.3 * float(np.ptp(to_right[:, 1, arms.OUT])), places=6)

        # braced(): the hands swing on a little past her weight and are still before the clip ends
        sway = moves.braced("l", np.linspace(0.0, 1.2, 73))[..., arms.FORE]
        self.assertGreater(np.ptp(sway[:, 0]), 3.0)
        np.testing.assert_allclose(sway[52:], sway[-1:].repeat(21, 0), atol=1e-6)

        # model_hips() exact start/end bounds, monotonicity, and angular rate cap <= 1200 deg/s
        t_mh = np.linspace(0.0, 0.6, 61)
        mh = moves.model_hips(t_mh)
        self.assertAlmostEqual(float(mh[0]), 0.0, places=6)
        self.assertAlmostEqual(float(mh[10]), 0.0, places=6)  # t = 0.10 = 0.5 * JOG_STOPS
        self.assertAlmostEqual(float(mh[-1]), 180.0, places=4)
        self.assertTrue((np.diff(mh) >= -1e-9).all())
        self.assertLessEqual(float(np.diff(mh).max() / 0.01), moves.HIPS_DEG_PER_SEC + 1.0)

        # mirror() swaps left/right limbs and negates Y across pelvis/ankle/ball
        with mock.patch.object(build_clips, "SOURCE", self.bvh_src):
            orig = self.studio.take("Male2_C2_RunToStand")
        mir = moves.mirror(self.studio.rig, orig)
        np.testing.assert_allclose(mir.pelvis[:, 1], -orig.pelvis[:, 1], atol=1e-6)
        np.testing.assert_allclose(mir.ankle["l"][:, 0], orig.ankle["r"][:, 0], atol=1e-6)
        np.testing.assert_allclose(mir.ankle["l"][:, 1], -orig.ankle["r"][:, 1], atol=1e-6)
        np.testing.assert_allclose(mir.ball["r"][:, 1], -orig.ball["l"][:, 1], atol=1e-6)

        # Exact root displacement, timing, and directional signs on built moves
        fps = loops.FPS
        self.assertEqual(len(self.clips["JogStart"].root), 23)
        self.assertEqual(len(self.clips["SprintStart"].root), 58)
        self.assertAlmostEqual(float(self.clips["JogStart"].root[0, 0]), 0.0, places=5)
        self.assertAlmostEqual(float((self.clips["JogStart"].root[-1, 0] - self.clips["JogStart"].root[-2, 0]) * fps), 380.0, delta=2.0)
        self.assertAlmostEqual(float((self.clips["SprintStart"].root[-1, 0] - self.clips["SprintStart"].root[-2, 0]) * fps), 590.0, delta=2.0)

        # Exact integrated stopping distances & zero terminal speed
        self.assertAlmostEqual(float(self.clips["JogStopL"].root[-1, 0]), 38.0, places=3)
        self.assertAlmostEqual(float(self.clips["JogStopAirL"].root[-1, 0]), 76.0, places=3)
        self.assertAlmostEqual(float(self.clips["SprintStopL"].root[-1, 0]), 73.75, places=3)
        for name in ("JogStopL", "JogStopAirR", "SprintStopR"):
            rx = self.clips[name].root[:, 0]
            self.assertAlmostEqual(float(rx[-1] - rx[-2]), 0.0, places=5)
        # JogStopAir keeps full 380 cm/s jog velocity during the first 0.10 s (BRAKES)
        air_rx = self.clips["JogStopAirL"].root[:, 0]
        self.assertAlmostEqual(float((air_rx[3] - air_rx[0]) / (3.0 / fps)), 380.0, delta=1.0)

        # Turn signs and chest-leads-pelvis sign
        pelv_idx, chest_idx = self.studio.rig.index["pelvis"], self.studio.rig.index["spine_05"]
        yaw_of = lambda m: float(np.degrees(np.arctan2((m @ [1.0, 0.0, 0.0])[1], (m @ [1.0, 0.0, 0.0])[0])))
        for name, sign in (("TurnL90", 1.0), ("TurnR90", -1.0)):
            tr = self.clips[name].turn
            self.assertEqual(len(tr), 43)
            np.testing.assert_allclose(self.clips[name].root, 0.0, atol=1e-7)
            # At t=0.12s (frame 7), chest leads pelvis in the turn direction
            lead_diff = yaw_of(tr[7, chest_idx]) - yaw_of(tr[7, pelv_idx])
            self.assertGreater(sign * lead_diff, 5.0, f"{name} chest failed to lead pelvis")

        # Pivots reach exact braking apex and turn opposite directions for L (-yaw) vs R (+yaw)
        self.assertAlmostEqual(float(self.clips["PivotL"].root[:, 0].max()), 73.75, delta=0.5)
        self.assertAlmostEqual(float(self.clips["JogPivotL"].root[:, 0].max()), 38.0, delta=0.5)
        self.assertLess(yaw_of(self.clips["JogPivotL"].turn[15, pelv_idx]), -20.0)
        self.assertGreater(yaw_of(self.clips["JogPivotR"].turn[15, pelv_idx]), 20.0)

        # IdleShift, JumpRiseStand, Fall, and Land exact vertical/lateral kinematic signs
        shift_clip = self.clips["IdleShift"]
        self.assertEqual(len(shift_clip.pelvis), 211)
        self.assertGreater(float(shift_clip.pelvis[69, 1] - shift_clip.pelvis[0, 1]), 3.0)  # weight shifts onto +Y left leg
        jrs = self.clips["JumpRiseStand"]
        self.assertEqual(len(jrs.pelvis), 21)
        self.assertLess(float(jrs.pelvis[2, 2]), float(jrs.pelvis[0, 2]) - 1.0)  # early dip at t~0.033s
        fall_clip = self.clips["Fall"]
        self.assertEqual(len(fall_clip.pelvis), 49)
        self.assertGreater(float(fall_clip.pelvis[20, 2]), float(fall_clip.pelvis[0, 2]) + 4.0)  # reach > drawn height
        # The feet close 0.2 to 0.37 s after the last plant, and she is upright 0.45 s after a landing
        for name, last, closing in (("JogStopL", "r", "l"), ("JogStopR", "l", "r"), ("JogStopAirL", "l", "r"), ("JogStopAirR", "r", "l")):
            on = {s: max(c.on for c in self.clips[name].contacts if c.side == s) for s in "lr"}
            self.assertTrue(0.2 <= on[closing] - on[last] <= 0.37, f"{name} closes after {on[closing] - on[last]:.2f} s")
        self.assertGreater(float(self.clips["Land"].pelvis[27, 2]), float(self.clips["Land"].pelvis[-1, 2]) - 1.5)
        # Out of a sprint she gives at first and is nearly upright by the time her feet have met.
        for name in ("SprintStopL", "SprintStopR"):
            hips = self.clips[name].pelvis[:, 2]
            self.assertLess(float(hips[10:24].min()), float(hips[-1]) - 3.5)    # a clear give. Deeper than 74 cm in the game is a crouch
            self.assertGreater(float(hips[30]), float(hips[-1]) - 2.5)
            at = self.studio.rig.forward(self.clips[name].turn, self.clips[name].pelvis)
            up = at[:, self.studio.rig.index["neck_01"]] - at[:, self.studio.rig.index["pelvis"]]
            self.assertGreater(float(np.degrees(np.arctan2(up[:, 0], up[:, 2])).min()), -10.0)     # she does not lean back on it
        # In both runs the hand turns round behind her on a bent elbow that stands out to the side. This rig has its own arm lengths
        # and keeps its chest still, so compare with the late fold on the same rig.
        joint = self.studio.rig.index
        def behind(swing, lean):
            """Bend of each elbow, and how far out it stands, as the hand is furthest behind a trunk that leans by `lean`."""
            turn = np.broadcast_to(np.eye(3), (201, len(self.studio.rig.names), 3, 3)).copy()
            body.tilt(self.studio.rig, turn, 0.0, lean)
            arms.pose(self.studio.rig, turn, arms.swing(swing, np.linspace(0.0, 1.0, 201)))
            at = self.studio.rig.forward(turn, np.zeros((201, 3)))
            out = []
            for s in "lr":
                shoulder, elbow, hand = (at[:, joint[f"{k}_{s}"]] for k in ("upperarm", "lowerarm", "hand"))
                rear = (hand - shoulder)[:, 0].argmin()
                out.append((float(check.angle(elbow - shoulder, hand - elbow)[rear]), abs(float((elbow - shoulder)[rear, 1]))))
            return out
        for swing, lean in ((recipes.JOG_ARMS, 10.0), (recipes.SPRINT_ARMS, 16.0)):
            late = replace(swing, bend=0.05, early=0.0)     # the fold comes after the hand has turned round
            for (bend, out), (before, _) in zip(behind(swing, lean), behind(late, lean)):
                self.assertGreater(bend, before + 3.0)  # a softer second fold leaves less to gain than the first version had
                self.assertGreater(out, 8.0)
        # The last foot of a stop closes beside the other one, near enough to Idle for the game to leave it there.
        ball = {s: self.studio.rig.index[f"ball_{s}"] for s in "lr"}
        idle = self.studio.rig.forward(self.clips["Idle"].turn[:1], self.clips["Idle"].pelvis[:1])[0]
        apart = abs(idle[ball["l"], 0] - idle[ball["r"], 0])
        for name in ("JogStopL", "JogStopR", "JogStopAirL", "JogStopAirR", "SprintStopL", "SprintStopR"):
            clip = self.clips[name]
            at = self.studio.rig.forward(clip.turn[-1:], clip.pelvis[-1:])[0]
            self.assertLess(abs(at[ball["l"], 0] - at[ball["r"], 0]), min(apart, 6.0), name)
            for j in ball.values():
                self.assertLess(float(np.linalg.norm((at[j] - idle[j])[:2])), 9.0, name)
        # The arms run out of a stride evenly as a reversal begins.
        left = moves.slowing(np.array([-0.1, 0.0, 0.1, 0.2, 0.5]))
        np.testing.assert_allclose(left, [-0.1, 0.0, 0.075, 0.1, 0.1], atol=1e-9)
        # A leap never hangs in one pose: hands and knees go on moving through its middle.
        for name in ("JumpRunL", "JumpRunR"):
            at = self.studio.rig.forward(self.clips[name].turn[12:28], self.clips[name].pelvis[12:28])
            for joint in ("hand_l", "hand_r", "calf_l", "calf_r"):
                own = at[:, self.studio.rig.index[joint]] - at[:, self.studio.rig.index["pelvis"]]
                self.assertGreater(float(np.linalg.norm(np.diff(own, axis=0), axis=1).sum()), 4.0, f"{name} {joint}")
        # It opens both arms sideways and one stays lower.
        rig = self.studio.rig
        for name in ("JumpRunL", "JumpRunR"):
            clip = self.clips[name]
            at = rig.forward(clip.turn[[20]], clip.pelvis[[20]])[0]
            wide = [abs(at[rig.index[f"hand_{s}"], 1] - at[rig.index["pelvis"], 1]) for s in "lr"]
            self.assertGreater(min(wide), 35.0, name)
            raised = []
            for s in "lr":
                upper = at[rig.index[f"lowerarm_{s}"]] - at[rig.index[f"upperarm_{s}"]]
                raised.append(float(np.degrees(np.arctan2(abs(upper[1]), -upper[2]))))
            self.assertGreater(max(raised), 65.0, name)
            self.assertGreater(max(raised) - min(raised), 8.0, name)
            self.assertGreater(abs(at[rig.index["hand_l"], 2] - at[rig.index["hand_r"], 2]), 1.0, name)
        land_clip = self.clips["Land"]
        self.assertEqual(len(land_clip.pelvis), 40)
        self.assertLess(float(land_clip.pelvis[9, 2]), 72.0)  # deep landing crouch at t=0.15s
        self.assertGreater(float(land_clip.pelvis[-1, 2]), 83.0)  # recovered upright by end

    def test_jog_start_steps_straight_into_the_left_strike(self):
        start, jog = self.clips["JogStart"], self.clips["Jog"]
        # The two feet already down in Idle lift in turn. Only the right foot lands inside
        # the start. The left landing is shared with key zero of the loop, which owns its contact.
        self.assertEqual([(c.side, c.on) for c in start.contacts if c.on >= 0.0], [("r", 10 / 60)])
        self.assertEqual([(c.side, c.on) for c in jog.contacts if c.on == 0.0], [("l", 0.0)])
        t = np.arange(len(start.root)) / loops.FPS
        self.assertEqual(t[-1], 22 / 60)
        np.testing.assert_array_equal(np.flatnonzero(moves.planted_frames(start.contacts, "l", t)), np.arange(9))
        np.testing.assert_array_equal(np.flatnonzero(moves.planted_frames(start.contacts, "r", t)), np.r_[0:2, 10:17])
        # The short step changes the spacing of the contacts, not the acceleration to 380 cm/s.
        np.testing.assert_allclose(start.root[:, 0], 380.0 * np.where(t <= .25, 2.0 * t**2, t - .125), atol=1e-6)
        rig = self.studio.rig
        foot = [rig.index["foot_l"], rig.index["ball_l"]]
        final = rig.forward(start.turn[-1:], start.pelvis[-1:])[0, foot]
        strike = rig.forward(jog.turn[:1], jog.pelvis[:1])[0, foot]
        self.assertLess(float(np.linalg.norm(final - strike, axis=1).max()), check.LIMITS["drift_cm"])

    def test_running_leap_rejoins_the_jog_on_the_opposite_foot(self):
        rig, jog = self.studio.rig, self.clips["Jog"]
        feet = [rig.index[f"{bone}_{side}"] for side in "lr" for bone in ("foot", "ball")]
        for name, frame in (("JumpRunL", len(jog.turn) // 2), ("JumpRunR", 0)):
            leap = self.clips[name]
            landing = rig.forward(leap.turn[-1:], leap.pelvis[-1:])[0, feet]
            strike = rig.forward(jog.turn[frame:frame + 1], jog.pelvis[frame:frame + 1])[0, feet]
            np.testing.assert_allclose(landing, strike, atol=1e-6, err_msg=name)

    def test_running_leap_forearms_roll_smoothly(self):
        rig = self.studio.rig
        for name in ("JumpRunL", "JumpRunR"):
            for side in "lr":
                elbow = f"lowerarm_{side}"
                turn = self.clips[name].turn[:, rig.index[elbow]]
                axis = rig_mod.unit(rig.offset(elbow, f"hand_{side}"))
                # Resolve each change in the forearm's own axes so lifting the arm doesn't count
                # as roll. Sum absolute twists so a snap and its return cannot cancel out.
                roll = rig_mod.twist(turn[:-1].transpose(0, 2, 1) @ turn[1:], axis)
                travel = np.convolve(np.abs(roll), np.ones(5), mode="valid")
                self.assertLess(float(travel.max()), 10.0, f"{name} {elbow} from frame {travel.argmax()}")

    def test_export_check_rejects_a_forearm_snap_and_return(self):
        rig = self.studio.rig
        clip = self.clips["JumpRunR"]
        turn = clip.turn.copy()
        axis = rig_mod.unit(rig.offset("lowerarm_l", "hand_l"))
        arm = rig.index["lowerarm_l"]
        turn[10, arm] = turn[10, arm] @ rig_mod.about(axis, 8.)
        at = rig.forward(turn, clip.pelvis)
        row = build_clips.measure(self.studio, clip, turn, at)
        self.assertGreater(row["forearm_roll_5_deg"][0], 10.)
        self.assertLess(row["forearm_roll_5_deg"][1], 10.)
        self.assertIn("forearm_roll_5_deg", row["faults"])

    def test_checker_measurements_penetration_and_all_fault_branches(self):
        checker = self.studio.checker
        # Measure diverse clips: Walk (loop+shape), Sprint (LONG_KICKS+ankle_stretch), StairUpJog (rising+floor), JogStopAirL (move)
        for name in ("Walk", "Sprint", "StairUpJog", "JogStopAirL", "JogPivotL", "Idle"):
            clip = self.clips[name]
            at = self.studio.rig.forward(clip.turn, clip.pelvis)
            row = build_clips.measure(self.studio, clip, clip.turn, at, hand_step=max(1, len(clip.turn) // 6))
            self.assertEqual(row["clip"], name)
            if name == "Walk":
                self.assertIn("shape", row)
                self.assertIn("hip_height_cm", row["shape"])
            if name == "Sprint":
                self.assertIn("swing_ankle_l_stretch", row)
            if name in ("JogStopAirL", "JogPivotL"):
                self.assertIn("move", row)

        # hands() convenience wrapper & penetration detection (place hand inside pelvis corner < 6 cm from vertices)
        idle = self.clips["Idle"]
        at_pen = self.studio.rig.forward(idle.turn[:2], idle.pelvis[:2])
        pelv_shift = idle.pelvis[0] - self.studio.rig.head[self.studio.rig.index["pelvis"]]
        at_pen[0, self.studio.rig.index["hand_l"]] = pelv_shift + np.array([3.2, 4.8, 93.4])
        hand_clear = checker.hands(idle.turn[:2], at_pen, [0])
        self.assertLess(hand_clear["l"][0], 0.0)

        # move() with non-overlapping windows exercises empty `apart` -> stance_cm == 0.0
        jstop = self.clips["JogStopAirL"]
        at_js = self.studio.rig.forward(jstop.turn, jstop.pelvis)
        mv_no_overlap = checker.move(jstop.turn, at_js, "l", {"l": [[0.2, 0.5]], "r": [[0.6, 0.9]]})
        self.assertEqual(mv_no_overlap["stance_cm"], 0.0)

        # contact() with < 2 frames window and empty windows
        drift, low, _ = checker.contact(idle.turn[:2], at_pen[:2], "l", [[0.1, 0.11]], floor=None)
        self.assertIsNone(low)
        self.assertEqual(drift, 0.0)

        # Unit-test every fault branch in loop_faults, side_faults, faults, outside
        clean_row = {
            "clip": "Sprint", "loop": True, "closure_cm": 0.0, "closure_deg": 0.0,
            "velocity_jump_cm_s": 5.0, "velocity_step_inside_cm_s": 5.0,
            "speed_cm_s": 590.0, "steps_per_sec": 3.75,
            "shape": {"open_knee_deg": [12.0, 12.0], "uneven_yaw_deg": 1.0, "uneven_track_cm": 0.5, "toe_step_at_strike_deg": [0.5, 0.5]},
        }
        for s in "lr":
            clean_row.update({
                f"drift_{s}_cm": 0.2, f"sole_low_{s}_cm": 0.0, f"knee_{s}_deg": [15.0, 90.0],
                f"elbow_{s}_deg": [25.0, 60.0], f"knee_{s}_snap_deg": 5.0,
                f"swing_ankle_{s}_stretch": 1.2, f"swing_low_{s}_cm": 0.0,
            })
        for part in ("hand", "forearm", "armlet"):
            clean_row[f"{part}_clear_cm"] = {"l": [3.0, 0], "r": [3.0, 0]}
        self.assertEqual(check.faults(clean_row, 590.0, 3.75), [])

        bad_row = dict(clean_row)
        bad_row.update({
            "closure_cm": 0.5, "closure_deg": 1.0, "velocity_jump_cm_s": 80.0,
            "speed_cm_s": 500.0, "steps_per_sec": 2.5,
            "drift_l_cm": 3.0, "sole_low_l_cm": -2.0, "knee_l_deg": [1.0, 160.0],
            "elbow_l_deg": [2.0, 6.0], "knee_l_snap_deg": 35.0,
            "swing_ankle_l_stretch": 3.5, "swing_low_l_cm": -3.0,
            "hand_clear_cm": {"l": [-0.5, 0], "r": [3.0, 0]},
            "forearm_clear_cm": {"l": [0.1, 0], "r": [3.0, 0]},
            "armlet_clear_cm": {"l": [0.0, 0], "r": [3.0, 0]},
            "shape": {"open_knee_deg": [1.0, 40.0], "uneven_yaw_deg": 12.0, "uneven_track_cm": 4.0, "toe_step_at_strike_deg": [5.0, 5.0]},
        })
        found = set(check.faults(bad_row, 590.0, 3.75))
        for code in (
            "closure_cm", "closure_deg", "velocity_jump", "speed", "cadence",
            "drift_l", "sole_low_l", "knee_l", "elbow_l", "elbow_arc_l",
            "knee_snap_l", "swing_ankle_l", "swing_low_l", "hand_l", "forearm_l", "armlet_l",
            "open_knee_deg", "uneven_yaw_deg", "uneven_track_cm", "toe_step_at_strike_deg",
        ):
            self.assertIn(code, found)

        # Move fault branch
        move_row = dict(clean_row, clip="JogStopAirL", loop=False)
        del move_row["shape"]
        move_row["move"] = {"hips_low_cm": 60.0, "brake_knee_deg": 20.0, "brake_step_deg": 25.0, "knee_off_foot_deg": 60.0, "stance_cm": 90.0}
        self.assertEqual(len(check.faults(move_row, 0.0, 0.0)), 5)

    def test_build_clips_quaternion_joins_jobs_and_cli(self):
        # quaternion() across all 4 diagonal argmax cases (identity and 180 deg about X, Y, Z)
        mats = np.stack([
            np.eye(3),
            rig_mod.about([1.0, 0.0, 0.0], 180.0),
            rig_mod.about([0.0, 1.0, 0.0], 180.0),
            rig_mod.about([0.0, 0.0, 1.0], 180.0),
            rig_mod.about([1.0, 2.0, 3.0], 73.0),
        ])
        qs = build_clips.quaternion(mats)
        np.testing.assert_allclose(np.linalg.norm(qs, axis=1), 1.0, atol=1e-7)
        # Reconstruct rotation matrix from quaternion (x, y, z, w)
        for m, (x, y, z, w) in zip(mats, qs):
            rec = np.array([
                [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
            ])
            np.testing.assert_allclose(rec, m, atol=1e-6)

        # joins(), facts(), treads(), and _job() error / export_error paths
        met = build_clips.joins(self.studio, self.clips)
        self.assertEqual(len(met), len(build_clips.JOINS_AT))
        fact_doc = build_clips.facts(self.clips)
        self.assertEqual(fact_doc["schemaVersion"], 1)
        self.assertEqual(len(fact_doc["clips"]), len(self.clips))
        self.assertEqual(len(build_clips.treads(self.clips["StairUpJog"], 0)), 51)

        build_clips._start(str(self.work))
        walk = self.clips["Walk"]
        exp_dir = self.work / "exported"
        exp_dir.mkdir(exist_ok=True)
        walk_at = self.studio.rig.forward(walk.turn, walk.pelvis)
        bad_len = exp_dir / "bad_len.npz"
        np.savez(bad_len, turn=walk.turn[:5], at=walk_at[:5])
        with self.assertRaisesRegex(ValueError, "should have"):
            build_clips._job(walk, None, str(bad_len), 10)

        perturbed_at = walk_at.copy()
        perturbed_at[0, self.studio.rig.index["head"], 2] += 1.0
        bad_err = exp_dir / "bad_err.npz"
        np.savez(bad_err, turn=walk.turn, at=perturbed_at)
        err_row = build_clips._job(walk, None, str(bad_err), 15)
        self.assertGreater(err_row["export_error_cm"], 0.5)
        self.assertIn("export_error", err_row["faults"])

        # CLI main() run 1: --only StairUpJog --sheets --facts --fast (all output redirected to temp)
        stage_dir = self.root / "stage"
        facts_file = self.root / "HeroAnimation.json"
        mini = {k: self.clips[k] for k in ("Idle", "StairUpJog")}
        orig_draw = build_clips.draw
        compact_draw = lambda st, cl, tr, at_a, p: orig_draw(st, cl, tr, at_a, p, count=2, views=("side", "front"))
        buf1 = io.StringIO()
        with (
            contextlib.redirect_stdout(buf1),
            mock.patch.object(build_clips, "SOURCE", self.bvh_src),
            mock.patch.object(build_clips, "STAGE", stage_dir),
            mock.patch.object(build_clips, "FACTS", facts_file),
            mock.patch.object(build_clips, "ProcessPoolExecutor", _InlinePool),
            mock.patch.object(build_clips, "draw", compact_draw),
            mock.patch.object(build_clips.Studio, "clips", lambda _self: mini),
            mock.patch.object(build_clips, "joins", lambda _s, _c: met[:2]),
            mock.patch.object(sys, "argv", ["build_clips.py", "--work", str(self.work), "--only", "StairUpJog", "--sheets", "--facts", "--fast"]),
        ):
            rc1 = build_clips.main()
        self.assertIn(rc1, (0, 1))
        self.assertIn("StairUpJog", buf1.getvalue())
        self.assertTrue((self.work / "poses" / "Idle.npz").is_file())
        self.assertTrue((self.work / "sheets" / "StairUpJog.png").is_file())
        self.assertTrue(facts_file.is_file())
        written_facts = json.loads(facts_file.read_text(encoding="utf8"))
        self.assertEqual(len(written_facts["clips"]), len(mini))

        # Copy poses -> exported for --exported run (verifies clean rc == 0 and joints/report JSON)
        for cname, cobj in mini.items():
            np.savez(exp_dir / f"{cname}.npz", turn=cobj.turn, at=self.studio.rig.forward(cobj.turn, cobj.pelvis))

        clean_measure = lambda *_a, **_kw: {
            "clip": "Idle", "frames": 10, "drift_l_cm": 0.0, "drift_r_cm": 0.0,
            "knee_l_deg": [10.0, 20.0], "knee_r_deg": [10.0, 20.0], "knee_l_snap_deg": 0.0, "knee_r_snap_deg": 0.0,
            "hand_clear_cm": {"l": [5.0, 0], "r": [5.0, 0]}, "forearm_clear_cm": {"l": [5.0, 0], "r": [5.0, 0]},
            "armlet_clear_cm": {"l": [5.0, 0], "r": [5.0, 0]}, "hair_clear_cm": {"l": [5.0, 0], "r": [5.0, 0]},
            "swing_low_l_cm": 0.0, "swing_low_r_cm": 0.0, "pelvis_height_cm": [84.0, 86.0], "trunk_lean_deg": 1.0,
            "faults": [],
        }
        buf2 = io.StringIO()
        with (
            contextlib.redirect_stdout(buf2),
            mock.patch.object(build_clips, "SOURCE", self.bvh_src),
            mock.patch.object(build_clips, "STAGE", stage_dir),
            mock.patch.object(build_clips, "FACTS", facts_file),
            mock.patch.object(build_clips, "ProcessPoolExecutor", _InlinePool),
            mock.patch.object(build_clips, "_start", lambda _w: None),
            mock.patch.object(build_clips, "_studio", self.studio),
            mock.patch.object(build_clips, "Studio", lambda _w: self.studio),
            mock.patch.object(self.studio, "clips", lambda: mini),
            mock.patch.object(build_clips, "joins", lambda _s, _c: [{"clip": "Idle", "key": 0, "meets": "Idle", "phase": 0.0, "gap_cm": 2.5, "joint": "head"}]),
            mock.patch.object(build_clips, "measure", clean_measure),
            mock.patch.object(sys, "argv", ["build_clips.py", "--work", str(self.work), "--exported", "--fast"]),
        ):
            rc2 = build_clips.main()
        self.assertEqual(rc2, 0)
        self.assertIn("CLIPS 2 with faults 0", buf2.getvalue())
        self.assertTrue((stage_dir / "joints.json").is_file())
        self.assertTrue((stage_dir / "report.json").is_file())
        joints_doc = json.loads((stage_dir / "joints.json").read_text(encoding="utf8"))
        self.assertIn("StairUpJog", joints_doc["clips"])

        # Oversized facts guard (> 64 KiB raises ValueError)
        with (
            contextlib.redirect_stdout(io.StringIO()),
            mock.patch.object(build_clips, "SOURCE", self.bvh_src),
            mock.patch.object(build_clips, "FACTS", facts_file),
            mock.patch.object(build_clips, "ProcessPoolExecutor", _InlinePool),
            mock.patch.object(build_clips, "_start", lambda _w: None),
            mock.patch.object(build_clips, "_studio", self.studio),
            mock.patch.object(build_clips, "Studio", lambda _w: self.studio),
            mock.patch.object(self.studio, "clips", lambda: mini),
            mock.patch.object(build_clips, "joins", lambda _s, _c: []),
            mock.patch.object(build_clips, "measure", clean_measure),
            mock.patch.object(build_clips, "facts", lambda _c: {"blob": "x" * 70000}),
            mock.patch.object(sys, "argv", ["build_clips.py", "--work", str(self.work), "--only", "Idle", "--facts"]),
        ):
            with self.assertRaisesRegex(ValueError, "larger than 64 KiB"):
                build_clips.main()


if __name__ == "__main__":
    unittest.main()
