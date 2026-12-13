#!/usr/bin/env python3
"""Bake ART-010/020/021 from Shuangjin.terrain's controls and the committed city.

Rows increase south (+Y), columns east (+X). Landscape weights sample vertices;
the two independent shader textures sample texel centres. Run with --sync-footprints
only when updating the checked-in mirror after a building manifest change.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates, zoom

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / 'ArtSource/Terrain/Shuangjin.vars.json'
OUTPUT = ROOT / 'Staging/Terrain'
PREVIEW = ROOT / 'Saved/Previews/Terrain/ART-020-shuangjin-landmass.png'
LAYERS = ('WharfTimber', 'CanalFlagstone', 'CivicPlinth', 'TeahouseStone', 'TerraceAlley', 'ShrineHeadland')
SHELTER_SIZE = 2048
ROOF_RANGE_CM = 6000


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def load_inputs(config=CONFIG, *, sync=False, root=ROOT):
    data = root / 'Content/Data'
    cfg = read_json(config)
    graph = read_json(config.with_name('Shuangjin.terrain'))['Assets']['$values'][0]
    controls = graph['Automation']['Variables']
    bounds = read_json(data / 'ShuangjinBounds.json')
    districts = read_json(data / 'ShuangjinDistricts.json')['districts']
    city = read_json(data / 'ShuangjinBuildings.json')
    for key in ('landscapeResolution', 'vertexSpacingCm', 'landscapeHalfExtentCm', 'landscapeZScale', 'waterSurfaceZCm'):
        if cfg[key] != bounds[key]:
            raise ValueError(f'{key} differs from ShuangjinBounds.json')
    shelter = [bounds['shelterBounds' + k + 'Cm'] for k in ('MinX', 'MinY', 'MaxX', 'MaxY')]
    if (cfg['shelterBoundsCm'] != shelter or shelter != [-26400, -28800, 24800, 28800]
            or cfg['schemaVersion'] != 1 or cfg['seed'] != controls['Seed']
            or cfg['landscapeResolution'] != controls['Resolution'] or controls['Resolution'] != 1009
            or cfg['vertexSpacingCm'] != 100 or cfg['landscapeHalfExtentCm'] != 50400
            or cfg['landscapeZScale'] != 100 or cfg['waterSurfaceZCm'] != 0
            or cfg['u16ZeroElevation'] != 32768 or cfg['u16UnitsPerMeter'] != 128
            or tuple(cfg['groundLayers']) != LAYERS or set(cfg['canals']) != {'North', 'South', 'Cross'}):
        raise ValueError('Shuangjin graph, vertex grid, shelter bounds or channels violate the ART-010/020/021 contract')
    roofs = [{'id': b['id'], 'districtId': b['districtId'], 'shelterBox': b['shelterBox']} for b in city['buildings']]
    if (len(roofs) != 45 or len({b['id'] for b in roofs}) != 45 or len(districts) != 6
            or {b['districtId'] for b in roofs} != {d['id'] for d in districts}):
        raise ValueError('Expected 45 unique roofs across all six districts')
    if sync:
        # Keep each rectangle on one line so coordinate changes are easy to review.
        header = ',\n'.join(f'  "{key}": {json.dumps(value)}' for key, value in cfg.items() if key != 'roofFootprints')
        rows = ',\n'.join('    ' + json.dumps(b) for b in roofs)
        config.write_text('{\n' + header + ',\n  "roofFootprints": [\n' + rows + '\n  ]\n}\n', encoding='utf-8')
        cfg = read_json(config)
    if roofs != cfg['roofFootprints']:
        raise ValueError('Roof mirror differs from ShuangjinBuildings.json; review the manifest before --sync-footprints')
    return cfg, controls, sorted(districts, key=lambda d: d['index']), city


def shelter_texture(cfg):
    """Cover every nearest-sampled point in each closed Niagara box, including its max edge."""
    rgba = np.zeros((SHELTER_SIZE, SHELTER_SIZE, 4), dtype=np.uint8)
    rgba[..., 3] = 255
    x0, y0, x1, y1 = cfg['shelterBoundsCm']
    dx, dy = (x1 - x0) / SHELTER_SIZE, (y1 - y0) / SHELTER_SIZE
    for building in cfg['roofFootprints']:
        box = building['shelterBox']
        left, right = (int(np.floor((box[k] - x0) / dx)) for k in ('minXCm', 'maxXCm'))
        top, bottom = (int(np.floor((box[k] - y0) / dy)) for k in ('minYCm', 'maxYCm'))
        roof = box['roofZCm']
        if not (0 <= left < right < SHELTER_SIZE and 0 <= top < bottom < SHELTER_SIZE
                and 0 <= box['floorZCm'] < roof <= ROOF_RANGE_CM):
            raise ValueError(f"Invalid shelter box: {building['id']}")
        tile = rgba[top:bottom + 1, left:right + 1]
        if tile[..., 0].any():
            raise ValueError(f"Overlapping roofs cannot share an elevation texel: {building['id']}")
        hi, lo = divmod(round(roof * 65535 / ROOF_RANGE_CM), 256)
        tile[..., :3] = (255, hi, lo)
        # Ambient visibility falls away from the light at the eaves over the first 4 m.
        row, col = np.ogrid[:tile.shape[0], :tile.shape[1]]
        inset = np.minimum(np.minimum(row, bottom - top - row) * dy, np.minimum(col, right - left - col) * dx)
        tile[..., 3] = np.rint(228 - 84 * smooth(inset, 0, 400))
    return rgba


def smooth(v, low, high):
    t = np.clip((v - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


def byte(v):
    return np.rint(np.clip(v, 0, 1) * 255).astype(np.uint8)


def district_masks(x, y, districts):
    """Extend outermost districts to the collar. Quantize cumulative weights to conserve all 255 units."""
    px = np.clip(x * 100, min(d['minXCm'] for d in districts), max(d['maxXCm'] for d in districts) - 1)
    py = np.clip(y * 100, min(d['minYCm'] for d in districts), max(d['maxYCm'] for d in districts) - 1)
    total = np.zeros_like(x)
    for d in districts:
        inside = (px >= d['minXCm']) & (px < d['maxXCm']) & (py >= d['minYCm']) & (py < d['maxYCm'])
        prev = byte(total)
        total += gaussian_filter(inside.astype(np.float32), 2.2)
        yield byte(total) - prev
    if not np.allclose(total, 1):
        raise ValueError('District footprints must tile the playable rectangle exactly')


def inland(x, y, noise, controls):
    # Broad civic plinth to the north; stepped tea street, then two tiers of homes
    # with intermediate retaining banks. Stagger their toes along the contour.
    drift = noise(66)
    toe = x + 2.1 * drift + 1.3 * noise(25)
    z = np.interp(x, [-168, -80, 0, 58], [1.84, 2.38, 3.46, 4.88])
    civic = np.interp(x, [-80, -49, 20, 134], [2.4, 4.9, 6.0, 7.6])
    tea = 7.3 + 1.8 * smooth(toe, 90, 115) + 1.3 * smooth(toe, 120, 134) + y.clip(-145, 160) * 0.006
    z = mix(z, tea, smooth(toe, 59, 70))
    z = mix(z, civic, smooth(-y, 137, 154) * smooth(x, -81, -66))
    lower = 13 + np.clip((y + 230) / 80, 0, 4.5)
    upper = 20 + np.clip((y + 190) / 60, 0, 5.5)
    z = mix(z, lower, smooth(toe, 143, 156))
    z += (upper - lower) * (0.46 * smooth(toe, 179, 184) + 0.54 * smooth(toe, 194, 199))
    z += 1.6 * smooth(toe, 223, 230)
    # A broad saddle carries the shrine processional route out to the beacon;
    # keep the craggy headland profile outside the colonnade, not across it.
    plaza = smooth(y, 155, 184) * (1 - smooth(y, 234, 270)) * (1 - smooth(abs(x - 25), 104, 155))
    bench = controls['HeadlandM'] - 2 * smooth(x, -24, 40) + 4 * smooth(x, 60, 110)
    bluff = mix(controls['HeadlandM'] + 3.1 * drift + noise(23), bench, plaza)
    rise = y + (1 - plaza) * (6 * drift + 2 * noise(24))
    terraces = 0.45 * smooth(rise, 143, 160) + 0.33 * smooth(rise, 163, 173) + 0.22 * smooth(rise, 177, 192)
    z = mix(z, bluff, terraces)
    # Taper out the engineered profile into overlapping, dissected outer ridges.
    outer = np.maximum(smooth(x, 234, 350), smooth(abs(y), 282, 410))
    hills = controls['FoothillRiseM'] * smooth(x + 25 * drift, 226, 510)
    shoulder = np.interp(x, [-175, 100, 240], [6, 16, 26]) + hills
    relief = 10 * drift + 4.5 * noise(32) - 3 * abs(noise(15)) + 1.1 * noise(7) + 0.45 * noise(3)
    return mix(z, np.maximum(2, shoulder + relief), outer) + 0.024 * noise(4)


def seat_pads(z, x, y, city):
    # The gentle apron around each freestanding arch must not lift an adjacent floor.
    for b in city['openAirStructures'] + city['buildings']:
        if b['kind'] in ('Pier', 'BoatShed'):
            continue  # carried on piles, not fill
        cx, cy, cz = np.array(b['centerCm']) / 100
        box = b.get('shelterBox')
        rx = (box['maxXCm'] - box['minXCm']) / 200 if box else 3
        ry = (box['maxYCm'] - box['minYCm']) / 200 if box else 3
        col, row = round(cx) + z.shape[1] // 2, round(cy) + z.shape[0] // 2
        margin = int(max(rx, ry)) + 14
        sl = np.s_[row - margin:row + margin + 1, col - margin:col + margin + 1]
        distance = np.maximum(abs(x[sl] - cx) - rx, abs(y[sl] - cy) - ry)
        z[sl] = mix(cz - 0.02, z[sl], smooth(distance, 2, 12))


def waterways(x, y, cfg, controls, noise):
    """Return carved bed, shore blend and a velocity field shared by all water outputs."""
    coast_x, coast_y = np.transpose(cfg['coastXYm'])
    rough = smooth(y, 128, 180) + smooth(-y, 248, 312)
    # Perturb the coast polyline, not the 2-D distance field: the latter can fold
    # into tiny disconnected basins at the foot of the headland.
    rock = 7 * noise(24) + 2.4 * noise(8) + noise(3)
    shore = x - np.interp(y, coast_y, coast_x) + rough * rock[:, :1]
    channel = smooth(-x, 211, 432)
    bed = -mix(controls['QuayDepthM'], controls['ChannelDepthM'], channel) + 0.14 * noise(8)
    wet = 1 - smooth(shore, -3 - 8 * rough, 3 + 12 * rough)
    # Gradually turn the main estuary current along the coast. Blend unit vectors
    # across the junctions before normalizing; never blend wrapped angles.
    tide = 1 - smooth(shore, -25, 0)
    vx = (-0.12 + 0.1 * noise(50)) * tide
    vy = (0.54 + 0.18 * channel + 0.08 * noise(33)) * tide
    for canal in cfg['canals'].values():
        weight = np.zeros_like(x)
        tx, ty = np.zeros_like(x), np.zeros_like(y)
        points = np.array(canal['pointsM'])
        width = canal['halfWidthM']
        for a, b in zip(points, points[1:]):
            dx, dy = b - a
            length = np.hypot(dx, dy)
            t = np.clip(((x - a[0]) * dx + (y - a[1]) * dy) / length**2, 0, 1)
            r = np.hypot(x - a[0] - t * dx, y - a[1] - t * dy)
            cut = 1 - smooth(r, width - 1.5, width + 1.5)
            wet = np.maximum(wet, cut)
            bed = mix(bed, -controls['CanalDepthM'] + 0.32 * (r / width).clip(0, 1), cut)
            current = (1 - smooth(r, 0, width + 4)) * smooth(shore, -26, -1) * 0.55
            # One contribution per reach, not a double-speed pulse at every vertex.
            stronger = current > weight
            tx[stronger] = current[stronger] * dx / length
            ty[stronger] = current[stronger] * dy / length
            weight = np.maximum(weight, current)
        vx += tx
        vy += ty
    water = smooth(wet, 0, 0.9)
    vx = gaussian_filter(vx * water, 1.3)
    vy = gaussian_filter(vy * water, 1.3)
    return bed, wet, vx, vy


def flow_texture(vx, vy):
    axis = (np.arange(1024) + 0.5) * (len(vx) - 1) / 1024
    coords = np.meshgrid(axis, axis, indexing='ij')
    u, v = (map_coordinates(component, coords, order=1) for component in (vx, vy))
    speed = np.hypot(u, v)
    norm = np.maximum(speed, 1e-6)
    return byte(np.dstack((0.5 + 0.5 * u / norm, 0.5 + 0.5 * v / norm, speed)))


def generate(cfg, controls, districts, city, seed=None):
    n = cfg['landscapeResolution']
    rng = np.random.default_rng(cfg['seed'] if seed is None else seed)
    x, y = np.meshgrid(np.arange(n, dtype=np.float32) - n // 2, np.arange(n, dtype=np.float32) - n // 2)

    def noise(scale):
        dim = round(n / scale) + 1
        return zoom(rng.standard_normal((dim, dim), dtype=np.float32), n / dim, order=3)

    z = inland(x, y, noise, controls)
    seat_pads(z, x, y, city)
    bed, wet, vx, vy = waterways(x, y, cfg, controls, noise)
    z = mix(z, bed, wet)
    heights = np.rint(cfg['u16ZeroElevation'] + z * cfg['u16UnitsPerMeter'])
    if not np.all((heights >= 0) & (heights <= 65535)):
        raise ValueError('Landscape outside UE uint16 elevation range')
    masks = {f'Mask_{name}': mask for name, mask in zip(LAYERS, district_masks(x, y, districts), strict=True)}
    slope = np.hypot(*np.gradient(z))
    hollow = gaussian_filter(z, 2.8) - z
    flat = 1 - smooth(slope, 0.02, 0.115)
    masks.update(H16=heights.astype(np.uint16), WaterFlowMap=flow_texture(vx, vy),
                 Mask_Flow=byte(np.hypot(vx, vy)), Mask_Cavity=byte(0.24 + hollow * 3),
                 Mask_Puddle=byte(flat * (z > 0) * smooth(hollow * 12 + noise(2) * 0.38, 0.12, 0.83)),
                 Mask_InteriorDry=shelter_texture(cfg))
    return masks


def preview(maps, cfg, path):
    z = (maps['H16'].astype(float) - 32768) / 128
    dy, dx = np.gradient(z)
    light = (1 + 0.75 * dx + 0.52 * dy) / np.sqrt(1 + dx**2 + dy**2)
    buff, hill = np.array([207, 176, 129]), np.array([75, 101, 64])
    relief = mix(buff, hill, smooth(z, 4, 53)[..., None]) * light[..., None].clip(0.42, 1.2)
    relief[z <= 0] = np.array([65, 140, 134]) + z[z <= 0, None] * 4
    palette = [(116, 170, 157), (221, 198, 138), (147, 159, 174), (212, 132, 76), (147, 162, 99), (235, 225, 201)]
    districts = sum(maps['Mask_' + name][..., None] * np.array(col) / 255 for name, col in zip(LAYERS, palette))
    districts[z <= 0] *= 0.53
    # Crop both city panels to the same 576 m square, preserving the non-square roof projection.
    crop = np.s_[216:793, 208:785]
    overlay = Image.fromarray(relief[crop].astype('uint8')).resize((1152, 1152))
    roof = maps['Mask_InteriorDry']
    overlay.paste((181, 44, 24), (64, 0, 1088, 1152), Image.fromarray(roof[..., 0]).resize((1024, 1152)))
    sheet = Image.new('RGB', (2048, 2048), '#142c2a')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=24)
    panels = [('01   /   Elevation   +   shaded relief     ·     1008 m', relief),
              ('02   /   Wharf   Market   Civic   Tea   Lanes   Shrine', districts[crop]),
              ('03   /   Estuary   +   canal velocity     ·     RG tangent   B speed', maps['WaterFlowMap']),
              (f"04   /   {len(cfg['roofFootprints'])} roofs     ·     512 x 576 m shelter bounds", overlay)]
    for index, (title, image) in enumerate(panels):
        x, y = 1024 * (index % 2), 1024 * (index // 2)
        draw.text((x + 32, y + 15), title, font=font, fill='#f0e2bc')
        if not isinstance(image, Image.Image):
            image = Image.fromarray(image.astype('uint8'))
        sheet.paste(image.resize((960, 960), Image.Resampling.LANCZOS), (x + 32, y + 54))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--sync-footprints', action='store_true')
    args = parser.parse_args()
    inputs = load_inputs(args.config, sync=args.sync_footprints)
    maps = generate(*inputs, seed=args.seed)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, arr in maps.items():
        Image.fromarray(arr).save(args.output / f'T_Shuangjin_{name}.png')
    preview(maps, inputs[0], PREVIEW)
    print(f'Baked {len(maps)} Shuangjin maps; {PREVIEW.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
