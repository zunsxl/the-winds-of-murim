"""Measure landmark treads on the exported render surfaces, never their collision ramps.

    python -m tools.shuangjin.arch.landmarks.check_stairs
"""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np

from tools.shuangjin.arch.check_stairs import measure, profile, read_faces
from tools.shuangjin.arch.geo import rz
from tools.shuangjin.arch.joinery import MAX_RISE
from tools.shuangjin.common.frame import STAGE


# Independent survey transects in the local metre frame of each FBX.
# Mesh, foot X/Y, ascending yaw, bottom/top Z, riser count, going.
TIMBER = (
    ("BlackMarketDen_Shell", 10.9, -7.275, 90, -.513, 4, 26, .26),
    ("CanalWarehouse_Interior", -10.6, -2.9, 0, 0, 4.4, 25, .27),
    ("CustomsHouse_Interior", -12.64, 3.53, 0, 0, 1.225, 7, .25),
    ("CustomsHouse_Interior", -11.64, 6.075, -90, 1.225, 4.2, 17, .25),
    ("PortGuildhall_Interior", 11.42, 3.25, 0, 0, 2.3, 13, .27),
    ("PortGuildhall_Interior", 13.65, 6.49, 180, 2.3, 4.6, 13, 3.29 / 12),
    ("GrandTeahouse_Interior", 8.5, -6.95, 180, 0, 2.2, 13, .28),
    ("GrandTeahouse_Interior", 10.7, -10.31, 0, 2.2, 4.4, 13, .28),
    ("GrandTeahouse_Interior", -5.2, 5.2, -90, 4.4, 8.8, 25, 6.55 / 24),
    ("SignalTower_Interior", 2.9, 3.06, 90, 0, 3.75, 22, 5.45 / 21),
    ("SignalTower_Shell", -2.5, -1.3, 0, 3.75, 6.05, 13, .25),
    ("SignalTower_Shell", -1.7, 2.5, -90, 6.05, 8.35, 13, .25),
)
BLOCKS = (
    ("BlackMarketDen_Shell", 0, -7.14, 0, -.513, 0, 3, .32),
    ("BlackMarketDen_Shell", -10.14, 3.6, -90, -.513, 0, 3, .32),
    ("CustomsHouse_Shell", 0, -7.42, 0, -.6, 0, 4, .36),
    ("PortGuildhall_Shell", 0, -10.06, 0, -.6, 0, 4, .36),
    ("GrandTeahouse_Shell", -1.05, -12.72, 0, -.45, 0, 3, .36),
    ("MartialHall_Shell", -9, 0, -90, -.9, 0, 6, .4),
    ("HarborShrine_Shell", 0, -7.12, 0, -.6, 0, 4, .38),
    ("SignalTower_Shell", 5.72, 0, 90, -.45, 0, 3, .36),
    ("PortGuildhall_Fixtures", -2.55, 5, 90, 4.6, 4.835, 2, .30),
    ("MartialHall_Fixtures", 5, 0, -90, 0, .215, 2, .30),
    ("GrandTeahouse_Fixtures", -4.02, 2, -90, 0, .75, 5, .28),
    ("GrandTeahouse_Fixtures", 4.02, 2, 90, 0, .75, 5, .28),
)
# Secondary entrances. The two rear landings against retaining walls have
# opposing flights so that the way along the service alley stays open.
ENTRIES = {
    "D2-01": (("CanalWarehouse_Shell", -9.4, -7.95, 0, -.3, -.02, 2, .4),),
    "D3-01": (("CustomsHouse_Shell", 8.05, -8.61, 0, -.6, 0, 4, .34),
              ("CustomsHouse_Shell", 9.99, 8.09, -90, -.6, 0, 4, .32),
              ("CustomsHouse_Shell", 13.81, 8.09, 90, -.6, 0, 4, .32)),
    "D3-02": (("PortGuildhall_Shell", -12.5, 10.11, 180, -.6, 0, 4, .34),),
    "D4-01": (("GrandTeahouse_Shell", 7.47, 12.58, -90, -.45, 0, 3, .32),
              ("GrandTeahouse_Shell", 10.65, 12.58, 90, -.45, 0, 3, .32)),
}


@lru_cache(maxsize=3)
def surfaces(name):
    rows = json.loads((STAGE / "Manifest/Landmarks.json").read_text(encoding="utf-8"))["meshes"]
    row = next(r for r in rows if r["name"] == "SM_" + name)
    faces, materials = read_faces(row, np.eye(3))
    result = {mat: faces[materials == row["slots"].index(mat)]
              for mat in ("Stone_Step", "Stone_Paver", "Timber_Worn") if mat in row["slots"]}
    result["all"] = faces
    return result


def loaded_headroom(flight):
    """Check the central 1.8 m of each 2 m freight stair up to 3.2 m above each tread.

    Use the rendered quads, including framing without collision. Clip to the
    run of each tread so the sloping underside cannot count as an obstruction.
    """
    name, x, y, yaw, bottom, top, count, going = flight
    for part in ("Interior", "Shell", "Fixtures", "Roof"):
        mesh = name.rsplit("_", 1)[0] + "_" + part
        faces = (surfaces(mesh)["all"] - (x, y, 0)) @ rz(yaw)
        lo, hi = faces.min(axis=1), faces.max(axis=1)
        centre = (lo[:, 0] < .9) & (hi[:, 0] > -.9)
        for i in range(1, count):
            z = bottom + (top - bottom) * i / count
            start, end = (i - 1) * going, i * going
            candidates = faces[centre & (lo[:, 1] < end) & (hi[:, 1] > start)
                               & (lo[:, 2] < z + 3.2) & (hi[:, 2] > z + MAX_RISE + .01)]
            for face in candidates:
                poly = list(face)
                for axis, sign, bound in ((0, 1, -.9), (0, -1, .9), (1, 1, start), (1, -1, end)):
                    clipped = []
                    for p, q in zip(poly, poly[1:] + poly[:1]):
                        a, b = sign * (p[axis] - bound), sign * (q[axis] - bound)
                        if a >= 0:
                            clipped.append(p)
                        if a * b < 0:
                            clipped.append(p + (q - p) * (a / (a - b)))
                    poly = clipped
                if poly:
                    dz = np.asarray(poly)[:, 2] - z
                    if dz.max() > MAX_RISE + .01 and dz.min() < 3.2:
                        raise ValueError(f"{mesh} crosses tread {i} at {dz.min():.3f}..{dz.max():.3f} m")


def landing(name, origin, yaw, y, z):
    """Recover actual board and paving heights at the stair lip, allowing for bevels and joints."""
    floors = [f for mat, f in surfaces(name).items() if mat in ("Stone_Paver", "Timber_Worn")]
    faces = (np.concatenate(floors) - origin) @ rz(yaw)
    lo, hi = faces.min(axis=1), faces.max(axis=1)
    size = hi - lo
    spans = ((size[:, 2] < .0001) & (size[:, 0] > .07) & (size[:, 1] > .07)
             & (abs(lo[:, 2] - z) < .01) & (lo[:, 1] <= y + .016) & (hi[:, 1] >= y - .016))
    for x in (-.55, 0, .55):
        if not (spans & (lo[:, 0] <= x + .016) & (hi[:, 0] >= x - .016)).any():
            raise ValueError(f"missing landing at {name} x={x:g} y={y:g} z={z:g}")
    return lo[spans & (lo[:, 0] < .8) & (hi[:, 0] > -.8), 2]


def check(flight, timber):
    name, x, y, yaw, bottom, top, count, going = flight
    mat = "Timber_Worn" if timber or name.endswith("Fixtures") else "Stone_Step"
    faces = (surfaces(name)[mat] - (x, y, 0)) @ rz(yaw)
    mid = faces.mean(axis=1)
    if timber:
        run = (count - 1) * going
        in_flight = ((abs(mid[:, 0]) < 1) & (mid[:, 1] > 0) & (mid[:, 1] < run)
                     & (mid[:, 2] > bottom) & (mid[:, 2] < top))
        steps = profile(faces[in_flight], going + .02)
        if len(steps) != count - 1 or not np.allclose([s[0] for s in steps], np.arange(count - 1) * going + going / 2 + .012, atol=.001):
            raise ValueError("worn treads miss the landing or their prescribed going")
        # The den starts on the surveyed quay. All other timber flights
        # have a rendered floor at the foot. The tower exits onto its shell.
        if name != "BlackMarketDen_Shell":
            bottom = landing(name, (x, y, 0), yaw, -.075, bottom).min()
        deck = "SignalTower_Shell" if name == "SignalTower_Interior" else name
        top = landing(deck, (x, y, 0), yaw, run + .025, top).max()
        if name in ("CanalWarehouse_Interior", "CustomsHouse_Interior"):
            loaded_headroom(flight)
        return measure(steps, bottom, top)
    # Dressed stone varies across the width. Compare the lowest and highest
    # top face of successive courses so an uneven slab cannot hide a tall lip.
    size = np.ptp(faces, axis=1)
    slabs = mid[(size[:, 2] < .0001) & (size[:, 1] > going - .03) & (size[:, 0] > .1)]
    lo = hi = bottom
    maximum = 0
    for k in range(1, count):
        pos = going * (k - .5)
        level = bottom + (top - bottom) * k / count
        z = slabs[(abs(slabs[:, 0]) < 4) & (abs(slabs[:, 1] - pos) < .06) & (abs(slabs[:, 2] - level) < .01), 2]
        if not len(z) or z.min() <= hi:
            raise ValueError(f"missing or reversed tread {k}")
        maximum = max(maximum, z.max() - lo)
        lo, hi = z.min(), z.max()
    maximum = max(maximum, top - lo)
    if maximum > MAX_RISE + .000001:
        raise ValueError(f"rise {maximum:.5f} m")
    return maximum


def main():
    entries = tuple(flight for flights in ENTRIES.values() for flight in flights)
    for label, flights in (("timber", TIMBER), ("stone and platforms", BLOCKS), ("secondary entrances", entries)):
        maxima = []
        for flight in flights:
            try:
                maxima.append(check(flight, flights is TIMBER))
            except ValueError as error:
                raise ValueError(f"{flight[:3]}: {error}") from error
        print(f"{label}: {len(flights)} flights, largest rise {max(maxima):.5f} m")


if __name__ == "__main__":
    main()
