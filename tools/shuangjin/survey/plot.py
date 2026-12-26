"""Shaded survey plan for review: python -m tools.shuangjin.survey.plot [name e0 s0 e1 s1 px_per_m]"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from tools.shuangjin.common.frame import ROOT, load_city
from tools.shuangjin.survey import ground
from tools.shuangjin.survey.geom import door_point, lot_rect

OUT = ROOT / "Saved/Previews/survey"
SHEETS = {"city": (-36, -32, 484, 598, 3.2), "wide": (-275, -225, 725, 775, 1.6), "island": (0, 170, 240, 350, 7),
          "court": (205, 150, 350, 395, 7), "terraces": (280, 0, 450, 240, 8), "headland": (75, 370, 300, 545, 7),
          "customs": (30, 0, 300, 190, 6)}


def relief(e0, s0, e1, s1, px):
    w, h = int((e1 - e0) * px), int((s1 - s0) * px)
    ee, ss = np.meshgrid(e0 + (np.arange(w) + .5) / px, s0 + (np.arange(h) + .5) / px)
    z = np.empty(ee.shape)
    zone = np.empty(ee.shape, np.int8)
    T = 160
    for j in range(0, h, T):
        for i in range(0, w, T):
            q = (slice(j, j + T), slice(i, i + T))
            z[q], zone[q] = ground.load().surface(ee[q], ss[q])
    return z, zone


def draw(name, e0, s0, e1, s1, px, labels=True):
    city = load_city()
    z, zone = relief(e0, s0, e1, s1, px)
    gs, ge = np.gradient(z, 1 / px)
    n = np.sqrt(1 + ge ** 2 + gs ** 2)
    light = np.clip((ge * .55 + gs * .55 + .63) / n, 0, 1.3)
    land = zone > 0
    t = np.clip(z / 36, 0, 1)[..., None]
    col = (1 - t) * np.array([150, 156, 118]) + t * np.array([188, 176, 140])
    for k, c in ((3, (236, 224, 192)), (4, (240, 190, 140)), (5, (246, 226, 180)), (2, (196, 186, 160)), (6, (120, 120, 116))):
        col[zone == k] = c
    deep = np.clip(-z / 7, 0, 1)[..., None]
    wet = np.where(z[..., None] > 0, np.array([128, 116, 88]), (1 - deep) * np.array([96, 134, 130]) + deep * np.array([26, 62, 72]))
    col = np.where(land[..., None], col, wet)
    col = col * (0.45 + 0.62 * light[..., None])
    if px >= 1.5:
        step = 2.0 if px > 2 else 10.0
        k = np.floor(z / step)
        edge = (k[:-1, :-1] != k[1:, :-1]) | (k[:-1, :-1] != k[:-1, 1:])
        edge &= (zone[:-1, :-1] == 1) & (np.hypot(ge, gs)[:-1, :-1] < 1.6)
        col[:-1, :-1][edge] *= 0.80
    im = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im, "RGBA")
    P = lambda pts: [((p[0] - e0) * px, (p[1] - s0) * px) for p in pts]
    font = ImageFont.load_default(size=max(9, int(px * 1.7)))
    for b in city["banks"]:
        d.line(P(b["line"]), fill={"quay": (40, 40, 60), "cliff": (90, 60, 40), "landing": (200, 60, 40)}.get(b["kind"], (120, 130, 80)), width=2)
        if "crest" in b:
            d.line(P(b["crest"]), fill=(140, 90, 50, 120), width=1)
    for r in city["retaining"]:
        c = {"kerb": (110, 110, 90, 160), "garden": (90, 70, 40), "retaining": (70, 25, 15), "bund": (120, 130, 90)}[r["kind"]]
        d.line(P(r["line"]), fill=c, width={"kerb": 1, "garden": 1, "retaining": 2, "bund": 1}[r["kind"]])
    for lot in city["lots"]:
        d.polygon(P(lot_rect(lot)), outline=(20, 30, 30), fill=(150, 66, 44, 150) if lot["landmark"] else (60, 78, 74, 120))
        d.line(P([door_point(lot), (lot["te"], lot["ts"])]), fill=(255, 240, 200, 220), width=2)
    for w in city["walls"]:
        d.line(P(w["line"]), fill=(160, 20, 20), width=max(2, int(px * .4)))
    for c in city["covers"]:
        d.rectangle([*P([(c["e"], c["s"])])[0], *P([(c["e"] + c["w"], c["s"] + c["d"])])[0]], outline=(20, 90, 80), width=2)
    for p in city["piers"]:
        d.line(P(p["line"]), fill=(140, 96, 60), width=int(px * p["width"]))
    for c in city["crossings"]:
        d.line(P(c["deck"]), fill=(226, 212, 176), width=int(px * c["width"]))
    d.line(P(city["water"]["skiff"]), fill=(170, 230, 215, 160), width=2)
    r = city["sightline"]
    d.line(P([r["from"], r["to"]]), fill=(200, 40, 30, 200), width=1)
    d.line(P(city["rill"]["line"]), fill=(40, 110, 200), width=2)
    if labels:
        for lot in city["lots"]:
            if px >= 5 or lot["landmark"]:
                x, y = P([(lot["e"], lot["s"])])[0]
                d.text((x, y), f"{lot['id']}\n{lot['floor']:.1f}", fill="white", font=font, anchor="mm", stroke_width=1, stroke_fill="black", align="center")
        if px >= 3:
            for st in city["streets"]:
                for p in (st["points"][0], st["points"][-1]):
                    d.text(P([p])[0], f"{p[2]:.1f}", fill=(150, 20, 10), font=font, anchor="mm")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"plan_{name}.png"
    im.save(path)
    return path


if __name__ == "__main__":
    if len(sys.argv) == 7 and sys.argv[2] not in SHEETS:
        print(draw(sys.argv[1], *map(float, sys.argv[2:7])))
    else:
        for key in (sys.argv[1:] or SHEETS):
            print(draw(key, *SHEETS[key]))
