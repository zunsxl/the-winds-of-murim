"""Original ART-001 source-art construction; no engine or gameplay implementation.

Run from any directory. Requires numpy, scipy and Pillow. The authored curves and
shelf shapes below interpret approved L-E within technical-spec section 4.1.
No reference-image pixels or third-party assets are used.
"""
from pathlib import Path
import json
import hashlib
import numpy as np
from scipy import ndimage
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "ArtSource/v0.1.0/Landform"
SIZE = 4033


def smooth(a, b, value):
    t = np.clip((value - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    axis = (np.arange(SIZE, dtype=np.float32) - 2016) * 2
    x, y = np.broadcast_arrays(-axis[:, None], axis[None, :])
    radius = np.hypot(x, y)
    inside = (x / 800) ** 4 + (y / 600) ** 4 < 1
    # Signed distance to the approved camera boundary, in metres.
    distance = (ndimage.distance_transform_edt(~inside) -
                ndimage.distance_transform_edt(inside)).astype(np.float32) * 2
    # A continuous radial projection avoids nearest-boundary discontinuities
    # where the west and north slopes meet. A pointed ridge keeps its crest on
    # the boundary even while its height changes around the mountain shoulders.
    q = np.maximum(((x/800)**4+(y/600)**4)**.25, .3)
    cx, cy = x/q, y/q
    west = smooth(-240, -470, cy)
    crest = 78 + 9*np.sin(cx/147) + west*(203 + 21*np.cos(cx/91) + 10*np.sin(cx/47))
    width = 85 + west*(105 + 22*np.sin(cx/85))
    ridge = np.exp(-(np.abs(distance) / width) ** 1.3)
    floor = 14 + .008 * (x + 776) + 1.2 * np.sin(x / 180) * np.cos(y / 155)
    # Continuous, subdued wooded foothills beyond the single valley.
    outer = (45 + 20 * np.sin(x / 290 + np.sin(y / 520)) +
             15 * np.cos(y / 210 + np.sin(x / 370)) +
             8 * np.sin((x + y) / 110))
    outer = outer * (1 - smooth(2400, 3500, radius)) + 20 * smooth(2400, 3500, radius)
    cap_blend = 1-smooth(90, 240, distance)
    outer = outer*(1-cap_blend) + np.minimum(outer,crest-28)*cap_blend
    base = np.where(inside, floor, outer)
    height = base * (1 - ridge) + crest * ridge
    # Irregular shoulder folds die away at the crest, retaining boundary fit.
    folds = (11*np.sin(x/54+y/81)*np.sin(y/36) +
             5*np.sin(x/23-y/31) + 2*np.sin(x/11+y/17))
    height += folds * np.exp(-((distance + 125) / 100) ** 2) * smooth(15, 80, -distance)
    shelf_clear = np.zeros_like(height)
    shelves = [(430, -405, 145, 88, 98, 18, .26),
               (-25, -425, 118, 100, 112, -16, -.24),
               (-400, -400, 150, 78, 78, 28, .18)]
    for i,(sx, sy, rx, ry, elevation, rotation, bend) in enumerate(shelves):
        a = np.radians(rotation)
        u = ((x-sx)*np.cos(a)+(y-sy)*np.sin(a))/rx
        v = (-(x-sx)*np.sin(a)+(y-sy)*np.cos(a))/ry - bend*u*u
        angle = np.arctan2(v,u)
        shape = np.sqrt(u*u+v*v)*(1+.12*np.sin(3*angle+i)+.06*np.cos(5*angle-i))
        blend = 1 - smooth(.57, 1.65, shape)
        target = elevation + .016*(y-sy) + .008*(x-sx)
        height = height*(1-blend) + target*blend
        shelf_clear = np.maximum(shelf_clear, 1-smooth(.48, 1.05, shape))
    height = height.astype(np.float32)
    # The river leaves the valley, turns around a wooded outer shoulder, and
    # ends behind it rather than in the open foreground. The shoulder stays
    # below the height encoding ceiling and outside the playable ridge ring.
    shoulder = 305*np.exp(-(((x+2830)/470)**4+((y-930)/620)**4))
    height += (150-height)*(shoulder/305)*(1-smooth(3250,3500,radius))
    # Quiet outer ring is buried by ART-007 at integration; this is not a visible coastline.
    height = np.where(radius > 3800, -20, height).astype(np.float32)
    water = np.zeros_like(inside)
    distance_water = np.full(height.shape, 1e5, np.float32)
    channels = []
    # Main river: eastern edge; all upstream bends remain within the ridge ring.
    knots_x = np.array([-3200,-3030,-2790,-2510,-2180,-1800,-1500,-1200,-950,-800,-776,-650,-430,-190,80,320,540,630])
    knots_y = np.array([1000,1450,1670,1620,1290,1000,760,650,465,355,350,370,405,340,390,345,285,220])
    curve = PchipInterpolator(knots_x, knots_y)
    rx = np.arange(-3200, 500.5, .5)
    ry = curve(rx)
    rz = np.where(rx >= -776, .012*(rx+776),
                  -8*smooth(-776, -796, rx) - .003*np.maximum(-796-rx, 0))
    river = ("River", rx, ry, rz, 16.0)
    for name, end_x, source_x, source_y, source_z, bends in [
        ("North stream",500,610,-440,100,[610,590,555,575,535,510,500]),
        ("Middle stream",285,440,-445,90,[440,400,335,350,320,295,285]),
        ("South stream",-565,-450,-420,72,[-450,-475,-520,-495,-530,-555,-565]),
    ]:
        t = np.linspace(0, 1, 1800)
        sy = source_y + (float(curve(end_x))-source_y)*t
        sx = PchipInterpolator([0,.14,.36,.56,.76,.95,1],bends)(t)
        end_z = .012*(end_x+776)
        sz = end_z+(source_z-end_z)*(1-smooth(0,.38,t))+4*(1-t)
        # Match the receiving river's local longitudinal grade at the mouth.
        join = smooth(.88,.97,t)
        sz = sz*(1-join)+(.012*(sx+776))*join
        channels.append((name, sx, sy, sz, 4.8))
    # The receiving channel is applied last so tributary banks cannot dam it.
    channels.append(river)
    for name, cx, cy, cz, channel_width in channels:
        margin = 50
        sl = (slice(max(0,int(2016-(cx.max()+margin)/2)),min(SIZE,int(2016-(cx.min()-margin)/2)+1)),
              slice(max(0,int(2016+(cy.min()-margin)/2)),min(SIZE,int(2016+(cy.max()+margin)/2)+1)))
        qx, qy = x[sl], y[sl]
        points = np.column_stack((qx.ravel(), qy.ravel()))
        dist, idx = cKDTree(np.column_stack((cx, cy))).query(points)
        dist = dist.reshape(qx.shape).astype(np.float32)
        z = cz[idx].reshape(qx.shape).astype(np.float32)
        half = channel_width / 2
        cut = 1-smooth(half+3, half+32, dist)
        # Set the final bed, including fill where needed: a cut-only minimum
        # preserves depressions that turn a designed downhill profile uphill.
        h = height[sl]
        height[sl] = h*(1-cut) + z*cut
        water[sl] |= dist <= half
        distance_water[sl] = np.minimum(distance_water[sl], dist-half)
    # Slope and ecological patches define the authored layer art, not runtime placement.
    gy, gx = np.gradient(height, 2)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    patch = (np.sin(x/73 + np.sin(y/91)) + .55*np.cos(y/46-x/130) +
             .35*np.sin(x/31+y/52))
    fringe = smooth(190, 380, np.abs(y-25)) + smooth(460, 680, np.abs(x))
    forest = np.clip(.10 + .70*fringe + .24*patch, 0, 1)
    forest = np.where(inside, forest, np.clip(.78 + .12*patch, .55, .98))
    forest *= (1-smooth(32, 52, slope))
    forest *= 1-.95*shelf_clear
    scree = smooth(26, 48, slope) * .95
    scree = np.maximum(scree, smooth(170, 240, height)*ridge*.7)
    gravel = (1-smooth(0, 22, distance_water)) * .92
    gravel = np.where(water, 1, gravel)
    earth = np.clip(.04 + .09*(patch+1) + smooth(12, 24, slope)*.18, .02, .4)
    turf = np.clip(1-forest-scree*.65, .02, .98)
    layers = np.stack([turf, forest, earth, scree, gravel]).astype(np.float32)
    layers[0:2, water] = 0
    layers[0:4] *= (1-.85*gravel)
    layers /= layers.sum(axis=0)
    # Quantize with a residual on the largest channel: sum is exactly 255.
    weights = np.floor(layers*255).astype(np.uint8)
    residual = 255-weights.sum(axis=0).astype(np.uint16)
    biggest = np.argmax(layers, axis=0)
    for i in range(5):
        weights[i] += np.where(biggest == i, residual, 0).astype(np.uint8)
    encoded = np.rint((height-100)*128+32768)
    if encoded.min() < 0 or encoded.max() > 65535:
        raise ValueError("Terrain exceeds the approved 16-bit encoding")
    Image.fromarray(encoded.astype(np.uint16)).save(OUT/"T_HomeValley_Height.png")
    for name, data in zip(["Turf", "ForestFloor", "Earth", "Scree", "Gravel"], weights):
        Image.fromarray(data).save(OUT/f"T_HomeValley_Layer_{name}.png")
    Image.fromarray(water.astype(np.uint8)*255).save(OUT/"T_HomeValley_Water.png")
    paths = []
    for name,cx,cy,cz,w in channels:
        order = np.arange(len(cx)-1,-1,-4) if name=="River" else np.arange(0,len(cx),4)
        end = 0 if name=="River" else len(cx)-1
        if order[-1]!=end: order=np.append(order,end)
        paths.append({"name":name,"direction":"downstream","width_m":w,
                      "points_north_east_m":np.round(np.column_stack((cx[order],cy[order])),4).tolist()})
    (HERE/"channel-centrelines.json").write_text(json.dumps(paths,separators=(",",":"))+"\n")
    manifest = {
        "status": "Initial source-art pass; Unreal integration and visual approval pending",
        "art_ids": ["ART-001", "ART-017"],
        "basis_commit": "f9ab0821b0820685a6d9d0e0979361825a4288d7",
        "origin": "Made for this project through original numerical terrain authoring; no external asset or reference pixels used",
        "third_party_asset_license": "Not applicable: original project-made art",
        "generator": Path(__file__).name,
        "shelf_centres_north_east_m": [[a,b] for a,b,*_ in shelves],
        "files": [{"path": str(p.relative_to(ROOT)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(OUT.glob("*.png"))],
    }
    (HERE/"provenance.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print("Created seven ART-001 maps and ART-017 outer-land base.", flush=True)


if __name__ == "__main__":
    build()
