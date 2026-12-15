"""Geographic, OBB/SAT, spline sampling, pagination, and source-ledger helpers for Shuangjin v3."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import shuangjin_v3_specs as sp

CONNECTIVE_SOURCE_PAIRS: Tuple[str, ...] = (
    "ConnectiveStone",
    "WeatheredPlaster",
    "BazaarCloth",
    "CurvedFlagstone",
)


class TerrainGeography:
    """Read-only geographic oracle parsed from ArtSource/Terrain/Shuangjin.vars.json."""

    def __init__(self, vars_path: Path) -> None:
        raw = json.loads(vars_path.read_text(encoding="utf-8"))
        self.coast_cm: List[Tuple[float, float]] = sorted(
            ((float(pt[0]) * 100.0, float(pt[1]) * 100.0) for pt in raw["coastXYm"]),
            key=lambda p: p[1],
        )
        self.canals: Dict[str, Dict[str, Any]] = {}
        for cname, cdata in raw["canals"].items():
            pts_cm = [(float(pt[0]) * 100.0, float(pt[1]) * 100.0) for pt in cdata["pointsM"]]
            self.canals[cname] = {
                "halfWidthCm": float(cdata["halfWidthM"]) * 100.0,
                "pointsCm": pts_cm,
            }

    def coast_x_cm(self, y_cm: float) -> float:
        pts = self.coast_cm
        if y_cm <= pts[0][1]:
            return pts[0][0]
        if y_cm >= pts[-1][1]:
            return pts[-1][0]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if y0 <= y_cm <= y1:
                if abs(y1 - y0) < 1e-6:
                    return x0
                return x0 + ((y_cm - y0) / (y1 - y0)) * (x1 - x0)
        return pts[-1][0]

    @staticmethod
    def _point_to_segment_dist(
        px: float, py: float, ax: float, ay: float, bx: float, by: float
    ) -> Tuple[float, float, float, float]:
        dx, dy = bx - ax, by - ay
        len2 = dx * dx + dy * dy
        if len2 < 1e-6:
            return math.hypot(px - ax, py - ay), ax, ay, 0.0
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / len2))
        cx, cy = ax + t * dx, ay + t * dy
        return math.hypot(px - cx, py - cy), cx, cy, t

    def nearest_canal_info(self, x_cm: float, y_cm: float) -> Tuple[str, float, float]:
        """Return (canal_name, dist_to_centerline_cm, half_width_cm)."""
        best_name, best_dist, best_hw = "", 1e12, 0.0
        for cname, cdata in self.canals.items():
            pts, hw = cdata["pointsCm"], cdata["halfWidthCm"]
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                d, _, _, _ = self._point_to_segment_dist(x_cm, y_cm, ax, ay, bx, by)
                if d < best_dist:
                    best_name, best_dist, best_hw = cname, d, hw
        return best_name, best_dist, best_hw

    def is_in_estuary(self, x_cm: float, y_cm: float, margin_cm: float = 0.0) -> bool:
        return x_cm < self.coast_x_cm(y_cm) - margin_cm

    def is_in_canal(self, x_cm: float, y_cm: float, margin_cm: float = 0.0) -> bool:
        _, dist, hw = self.nearest_canal_info(x_cm, y_cm)
        return dist <= hw + margin_cm

    def is_in_water(self, x_cm: float, y_cm: float) -> bool:
        return self.is_in_estuary(x_cm, y_cm, 0.0) or self.is_in_canal(x_cm, y_cm, 0.0)

    def is_dry_land(
        self,
        x_cm: float,
        y_cm: float,
        coast_margin: float = sp.COAST_LAND_MARGIN_CM,
        canal_margin: float = sp.CANAL_LAND_MARGIN_CM,
    ) -> bool:
        if x_cm < self.coast_x_cm(y_cm) + coast_margin:
            return False
        return not self.is_in_canal(x_cm, y_cm, canal_margin)

    def sample_canal_point(self, canal_name: str, frac: float) -> Tuple[float, float, float, float]:
        """Sample point (x, y) and unit tangent (tx, ty) along a canal polyline by fraction [0, 1]."""
        return sample_polyline_frac(self.canals[canal_name]["pointsCm"], frac)


def _smoothstep(v: float, lo: float, hi: float) -> float:
    t = max(0.0, min(1.0, (v - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def _interp1d(x: float, xs: Sequence[float], ys: Sequence[float]) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i])
            return ys[i] + t * (ys[i + 1] - ys[i])
    return ys[-1]


def terrain_elevation_cm(x_cm: float, y_cm: float, district_num: int) -> int:
    """Deterministic stepped terrace/wharf elevation matching Shuangjin.vars.json."""
    xm, ym = x_cm / 100.0, y_cm / 100.0
    if district_num == 1:
        z_m = _interp1d(xm, (-168.0, -80.0), (1.84, 2.38))
        return int(round(max(180.0, min(240.0, z_m * 100.0))))
    if district_num == 2:
        z_m = _interp1d(xm, (-80.0, 0.0, 58.0, 65.0), (2.38, 3.46, 4.88, 5.00))
        return int(round(max(240.0, min(500.0, z_m * 100.0))))
    if district_num == 3:
        z_m = _interp1d(xm, (-80.0, -49.0, 20.0, 134.0, 150.0), (4.50, 4.90, 6.00, 7.60, 8.00))
        return int(round(max(450.0, min(800.0, z_m * 100.0))))
    if district_num == 4:
        tea = 7.3 + 1.8 * _smoothstep(xm, 90.0, 115.0) + 1.3 * _smoothstep(xm, 120.0, 134.0) + max(-145.0, min(160.0, ym)) * 0.006
        return int(round(max(650.0, min(1200.0, tea * 100.0))))
    if district_num == 5:
        lower = 13.0 + max(0.0, min(4.5, (ym + 230.0) / 80.0))
        upper = 20.0 + max(0.0, min(5.5, (ym + 190.0) / 60.0))
        z_m = lower + (upper - lower) * (0.46 * _smoothstep(xm, 179.0, 184.0) + 0.54 * _smoothstep(xm, 194.0, 199.0))
        z_m += 1.6 * _smoothstep(xm, 223.0, 230.0)
        return int(round(max(1250.0, min(2600.0, z_m * 100.0))))
    bench = 24.0 - 2.0 * _smoothstep(xm, -24.0, 40.0) + 4.0 * _smoothstep(xm, 60.0, 110.0)
    return int(round(max(1800.0, min(2800.0, bench * 100.0))))


def digest_int(key: str, mod: int) -> int:
    h = hashlib.sha256(f"{sp.SEED}:{key}".encode("utf-8")).digest()
    return int.from_bytes(h[:8], "big") % mod


def rotate_local_xy(lx: float, ly: float, yaw_deg: float) -> Tuple[int, int]:
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return int(round(lx * c - ly * s)), int(round(lx * s + ly * c))


def local_to_world(center: Sequence[int], yaw_deg: float, local: Sequence[int]) -> List[int]:
    rx, ry = rotate_local_xy(float(local[0]), float(local[1]), yaw_deg)
    return [int(center[0]) + rx, int(center[1]) + ry, int(center[2]) + int(local[2])]


def world_footprint_corners(
    center: Sequence[int], yaw_deg: float, footprint_cm: Sequence[Sequence[int]], pad_cm: float = 0.0
) -> List[Tuple[float, float]]:
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    cx, cy = float(center[0]), float(center[1])
    out: List[Tuple[float, float]] = []
    for px, py in footprint_cm:
        sx = px + (pad_cm if px >= 0 else -pad_cm)
        sy = py + (pad_cm if py >= 0 else -pad_cm)
        out.append((cx + sx * c - sy * s, cy + sx * s + sy * c))
    return out


def world_footprint_aabb(
    center: Sequence[int], yaw_deg: float, footprint_cm: Sequence[Sequence[int]]
) -> Tuple[int, int, int, int]:
    pts = [local_to_world(center, yaw_deg, (p[0], p[1], 0)) for p in footprint_cm]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def world_footprint_sample_points(
    center: Sequence[int], yaw_deg: float, footprint_cm: Sequence[Sequence[int]]
) -> List[Tuple[int, int]]:
    pts = [local_to_world(center, yaw_deg, (p[0], p[1], 0)) for p in footprint_cm]
    samples: List[Tuple[int, int]] = [(int(center[0]), int(center[1]))]
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        samples.append((p[0], p[1]))
        samples.append(((p[0] + q[0]) // 2, (p[1] + q[1]) // 2))
    return samples


def world_box_from_local(
    center: Sequence[int], yaw_deg: float, half_x: int, half_y: int, z0: int, z1: int
) -> List[int]:
    corners = [
        local_to_world(center, yaw_deg, (-half_x, -half_y, 0)),
        local_to_world(center, yaw_deg, (half_x, -half_y, 0)),
        local_to_world(center, yaw_deg, (half_x, half_y, 0)),
        local_to_world(center, yaw_deg, (-half_x, half_y, 0)),
    ]
    xs = [p[0] for p in corners]
    ys = [p[1] for p in corners]
    return [min(xs), min(ys), int(center[2]) + z0, max(xs), max(ys), int(center[2]) + z1]


def obb_overlap_sat(poly_a: Sequence[Tuple[float, float]], poly_b: Sequence[Tuple[float, float]]) -> bool:
    """Return True if two convex 2D polygons intersect (strict interior overlap)."""
    for poly in (poly_a, poly_b):
        n = len(poly)
        for i in range(n):
            p0, p1 = poly[i], poly[(i + 1) % n]
            ax, ay = -(p1[1] - p0[1]), p1[0] - p0[0]
            if abs(ax) < 1e-9 and abs(ay) < 1e-9:
                continue
            projs_a = [p[0] * ax + p[1] * ay for p in poly_a]
            projs_b = [p[0] * ax + p[1] * ay for p in poly_b]
            if max(projs_a) <= min(projs_b) + 1e-3 or max(projs_b) <= min(projs_a) + 1e-3:
                return False
    return True


def polyline_length(xy: Sequence[Tuple[float, float]]) -> float:
    return sum(math.hypot(bx - ax, by - ay) for (ax, ay), (bx, by) in zip(xy, xy[1:]))


def sample_polyline_at(xy: Sequence[Tuple[float, float]], s_target: float) -> Tuple[float, float, float, float]:
    """Sample (x, y, tx, ty) at arc-length s_target along polyline."""
    segs: List[Tuple[float, float, float, float, float]] = []
    total = 0.0
    for (ax, ay), (bx, by) in zip(xy, xy[1:]):
        slen = math.hypot(bx - ax, by - ay)
        segs.append((float(ax), float(ay), float(bx), float(by), slen))
        total += slen
    target = max(0.0, min(total, s_target))
    acc = 0.0
    for ax, ay, bx, by, slen in segs:
        if acc + slen >= target or slen < 1e-6:
            t = 0.0 if slen < 1e-6 else max(0.0, min(1.0, (target - acc) / slen))
            return ax + t * (bx - ax), ay + t * (by - ay), (bx - ax) / max(slen, 1e-6), (by - ay) / max(slen, 1e-6)
        acc += slen
    ax, ay, bx, by, slen = segs[-1]
    return bx, by, (bx - ax) / max(slen, 1e-6), (by - ay) / max(slen, 1e-6)


def sample_polyline_frac(xy: Sequence[Tuple[float, float]], frac: float) -> Tuple[float, float, float, float]:
    total = polyline_length(xy)
    return sample_polyline_at(xy, max(0.0, min(1.0, frac)) * total)


def project_to_polyline(px: float, py: float, xy: Sequence[Tuple[float, float]]) -> Tuple[float, float, float, float]:
    """Return (dist_cm, arc_s_cm, tx, ty) of closest point on polyline."""
    best_dist, best_s, best_tx, best_ty = 1e12, 0.0, 1.0, 0.0
    acc = 0.0
    for (ax, ay), (bx, by) in zip(xy, xy[1:]):
        slen = math.hypot(bx - ax, by - ay)
        d, _, _, t = TerrainGeography._point_to_segment_dist(px, py, float(ax), float(ay), float(bx), float(by))
        if d < best_dist:
            best_dist = d
            best_s = acc + t * slen
            best_tx = (bx - ax) / max(slen, 1e-6)
            best_ty = (by - ay) / max(slen, 1e-6)
        acc += slen
    return best_dist, best_s, best_tx, best_ty


def serialize_json(obj: Any) -> bytes:
    return (json.dumps(obj, separators=(",", ":"), ensure_ascii=True) + "\n").encode("utf-8")


def paginate_rows(
    kind: str, rows_by_district: Dict[int, List[Dict[str, Any]]]
) -> Tuple[List[Dict[str, Any]], Dict[str, bytes]]:
    """Paginate district rows into <= 64 KiB schemaVersion 3 SHA-256 indexed files."""
    descriptors: List[Dict[str, Any]] = []
    files: Dict[str, bytes] = {}
    for d_num in range(1, 7):
        rows = sorted(rows_by_district.get(d_num, []), key=lambda r: r.get("id", r.get("doorId", "")))
        if not rows:
            continue
        page_idx = 1
        cur_rows: List[Dict[str, Any]] = []
        cur_est = 128

        def _flush() -> None:
            nonlocal page_idx, cur_rows, cur_est
            if not cur_rows:
                return
            payload = {
                "schemaVersion": 3,
                "revision": sp.REVISION,
                "kind": kind,
                "district": d_num,
                "page": page_idx,
                "rows": cur_rows,
            }
            raw = serialize_json(payload)
            if len(raw) > sp.MAX_FILE_BYTES:
                raise ValueError(f"Page SJ_{kind}_D{d_num}_{page_idx:02d}.json exceeds {sp.MAX_FILE_BYTES} bytes ({len(raw)})")
            fname = f"SJ_{kind}_D{d_num}_{page_idx:02d}.json"
            files[fname] = raw
            descriptors.append(
                {
                    "kind": kind,
                    "district": d_num,
                    "page": page_idx,
                    "count": len(cur_rows),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            )
            page_idx += 1
            cur_rows = []
            cur_est = 128

        for row in rows:
            row_len = len(json.dumps(row, separators=(",", ":"), ensure_ascii=True).encode("utf-8")) + 2
            if cur_rows and (len(cur_rows) >= sp.MAX_ROWS_PER_PAGE or cur_est + row_len > sp.TARGET_PAGE_BYTES):
                _flush()
            cur_rows.append(row)
            cur_est += row_len
        _flush()
    return descriptors, files


def load_geography(repo_root: Optional[Path] = None) -> TerrainGeography:
    root = repo_root.resolve() if repo_root else Path(__file__).resolve().parents[2]
    vars_path = root / "ArtSource" / "Terrain" / "Shuangjin.vars.json"
    if not vars_path.is_file():
        raise FileNotFoundError(f"Missing terrain geography source: {vars_path}")
    return TerrainGeography(vars_path)


def check_source_ledger(repo_root: Path) -> List[str]:
    """Validate ArtSource/NanoBanana_Manifest.json ledger (152 pre-ARCH-002 or 160 post-ARCH-002)."""
    errors: List[str] = []
    manifest_path = repo_root / "ArtSource" / "NanoBanana_Manifest.json"
    if not manifest_path.is_file():
        return [f"Missing {manifest_path}"]
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    outputs = data.get("outputs", [])
    if not isinstance(outputs, list) or len(outputs) not in (152, 160):
        got = len(outputs) if isinstance(outputs, list) else type(outputs).__name__
        errors.append(f"Expected 152 (pre-ARCH-002) or 160 (post-ARCH-002) manifest entries, got {got}")
        return errors
    seen: set[str] = set()
    for entry in outputs:
        rel = entry.get("path") or entry.get("output") or ""
        if not rel or rel in seen:
            errors.append(f"Invalid or duplicate manifest path: {rel!r}")
            continue
        seen.add(rel)
        full = repo_root / rel
        if not full.is_file():
            errors.append(f"Missing source file: {rel}")
            continue
        raw = full.read_bytes()
        if raw.startswith(b"version https://git-lfs.github.com/spec/v1"):
            errors.append(f"LFS pointer not hydrated: {rel}")
            continue
        sha = entry.get("sha256", "")
        if sha and hashlib.sha256(raw).hexdigest() != sha:
            errors.append(f"SHA-256 mismatch for {rel}")
    if len(outputs) == 160:
        for fam in CONNECTIVE_SOURCE_PAIRS:
            for suffix in ("D", "H"):
                expected = f"ArtSource/Concepts_2D/Shuangjin/Connectives/T_SJ_{fam}_{suffix}.png"
                if expected not in seen:
                    errors.append(f"Missing post-ARCH-002 Connectives source pair entry: {expected}")
    return errors
